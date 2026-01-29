#!/usr/bin/env python3
"""
LoRa Image Receiver

Receives images transmitted over LoRa using SX1276 module with Raspberry Pi.
Supports Base64 decoding and JPEG decompression.

Author: Lydia Dede Obeng
Institution: Norfolk State University
Thesis: Real-Time Flood Monitoring Using Integrated Digital Twin with LoRa and LoRaWAN

Hardware:
    - Raspberry Pi 4 Model B
    - SX1276 LoRa Module (915 MHz)
    - 8dBi Omnidirectional Antenna (43.3 inches)

License: MIT
"""

import time
import base64
import struct
import argparse
from pathlib import Path
from datetime import datetime
from io import BytesIO

# Third-party imports
try:
    from PIL import Image
    import spidev
    import RPi.GPIO as GPIO
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install with: pip install Pillow spidev RPi.GPIO")
    exit(1)

# LoRa Configuration (must match transmitter)
FREQUENCY = 915E6
BANDWIDTH = 125000
SPREADING_FACTOR = 12
CODING_RATE = 5
SYNC_WORD = 0x12

# GPIO Pin Configuration
PIN_RST = 25
PIN_DIO0 = 4
PIN_CS = 8

# Packet Types
PKT_START = 0x01
PKT_DATA = 0x02
PKT_END = 0x03
PKT_ACK = 0x04
PKT_NACK = 0x05

# SX1276 Register Addresses
REG_FIFO = 0x00
REG_OP_MODE = 0x01
REG_FRF_MSB = 0x06
REG_FRF_MID = 0x07
REG_FRF_LSB = 0x08
REG_LNA = 0x0C
REG_FIFO_ADDR_PTR = 0x0D
REG_FIFO_RX_BASE_ADDR = 0x0F
REG_FIFO_RX_CURRENT_ADDR = 0x10
REG_IRQ_FLAGS = 0x12
REG_RX_NB_BYTES = 0x13
REG_PKT_SNR_VALUE = 0x19
REG_PKT_RSSI_VALUE = 0x1A
REG_MODEM_CONFIG_1 = 0x1D
REG_MODEM_CONFIG_2 = 0x1E
REG_MODEM_CONFIG_3 = 0x26
REG_SYNC_WORD = 0x39
REG_VERSION = 0x42

# Operating Modes
MODE_SLEEP = 0x00
MODE_STDBY = 0x01
MODE_RXCONTINUOUS = 0x05
MODE_LONG_RANGE = 0x80


class LoRaReceiver:
    """LoRa Image Receiver using SX1276 module."""
    
    def __init__(self, output_dir='./received_images'):
        """Initialize the LoRa receiver."""
        self.spi = None
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Reception state
        self.receiving = False
        self.image_buffer = bytearray()
        self.expected_packets = 0
        self.received_packets = set()
        self.filename = ""
        self.expected_size = 0
        
        # Statistics
        self.rssi_values = []
        self.snr_values = []
        self.start_time = None
        
        self._init_gpio()
        self._init_spi()
        self._init_lora()
        
    def _init_gpio(self):
        """Initialize GPIO pins."""
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        GPIO.setup(PIN_RST, GPIO.OUT)
        GPIO.setup(PIN_DIO0, GPIO.IN)
        
        # Reset the module
        GPIO.output(PIN_RST, GPIO.LOW)
        time.sleep(0.01)
        GPIO.output(PIN_RST, GPIO.HIGH)
        time.sleep(0.01)
        
    def _init_spi(self):
        """Initialize SPI communication."""
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz = 5000000
        self.spi.mode = 0
        
    def _write_register(self, address, value):
        """Write a value to a register."""
        self.spi.xfer2([address | 0x80, value])
        
    def _read_register(self, address):
        """Read a value from a register."""
        response = self.spi.xfer2([address & 0x7F, 0x00])
        return response[1]
        
    def _init_lora(self):
        """Initialize LoRa module for receiving."""
        # Check module version
        version = self._read_register(REG_VERSION)
        if version != 0x12:
            raise RuntimeError(f"Invalid SX1276 version: {hex(version)}")
        print(f"SX1276 detected, version: {hex(version)}")
        
        # Set sleep mode
        self._write_register(REG_OP_MODE, MODE_SLEEP | MODE_LONG_RANGE)
        time.sleep(0.01)
        
        # Set frequency
        frf = int((FREQUENCY * (2**19)) / 32E6)
        self._write_register(REG_FRF_MSB, (frf >> 16) & 0xFF)
        self._write_register(REG_FRF_MID, (frf >> 8) & 0xFF)
        self._write_register(REG_FRF_LSB, frf & 0xFF)
        
        # Set LNA gain (max gain, boost on)
        self._write_register(REG_LNA, 0x23)
        
        # Set modem config (must match transmitter)
        self._write_register(REG_MODEM_CONFIG_1, 0x72)
        self._write_register(REG_MODEM_CONFIG_2, (SPREADING_FACTOR << 4) | 0x04)
        self._write_register(REG_MODEM_CONFIG_3, 0x08)
        
        # Set sync word
        self._write_register(REG_SYNC_WORD, SYNC_WORD)
        
        # Set FIFO base addresses
        self._write_register(REG_FIFO_RX_BASE_ADDR, 0x00)
        
        print("LoRa receiver initialized")
        print(f"  Frequency: {FREQUENCY/1E6} MHz")
        print(f"  Spreading Factor: SF{SPREADING_FACTOR}")
        print(f"  Bandwidth: {BANDWIDTH/1000} kHz")
        
    def _get_rssi(self):
        """Get RSSI value of last packet."""
        rssi = self._read_register(REG_PKT_RSSI_VALUE)
        return -157 + rssi  # For high frequency port
        
    def _get_snr(self):
        """Get SNR value of last packet."""
        snr = self._read_register(REG_PKT_SNR_VALUE)
        if snr > 127:
            snr = snr - 256
        return snr / 4.0
        
    def _verify_crc(self, data):
        """Verify CRC16 checksum."""
        if len(data) < 2:
            return False
        received_crc = struct.unpack('>H', data[-2:])[0]
        calculated_crc = 0xFFFF
        for byte in data[:-2]:
            calculated_crc ^= byte
            for _ in range(8):
                if calculated_crc & 1:
                    calculated_crc = (calculated_crc >> 1) ^ 0xA001
                else:
                    calculated_crc >>= 1
        return received_crc == calculated_crc
        
    def _receive_packet(self):
        """Receive a single packet. Returns None if no packet available."""
        # Check for RX done flag
        irq_flags = self._read_register(REG_IRQ_FLAGS)
        
        if irq_flags & 0x40:  # RX Done
            # Get packet length
            length = self._read_register(REG_RX_NB_BYTES)
            
            # Set FIFO address to current RX address
            current_addr = self._read_register(REG_FIFO_RX_CURRENT_ADDR)
            self._write_register(REG_FIFO_ADDR_PTR, current_addr)
            
            # Read packet data
            packet = bytearray()
            for _ in range(length):
                packet.append(self._read_register(REG_FIFO))
                
            # Clear IRQ flags
            self._write_register(REG_IRQ_FLAGS, 0xFF)
            
            # Get signal quality
            rssi = self._get_rssi()
            snr = self._get_snr()
            
            return bytes(packet), rssi, snr
            
        return None, None, None
        
    def _process_start_packet(self, data):
        """Process START packet."""
        if len(data) < 10:
            return False
            
        self.expected_size = struct.unpack('>I', data[3:7])[0]
        self.expected_packets = struct.unpack('>H', data[7:9])[0]
        filename_len = data[9]
        if len(data) > 10 + filename_len:
            self.filename = data[10:10+filename_len].decode('utf-8', errors='ignore')
        else:
            self.filename = f"image_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            
        # Initialize buffer
        self.image_buffer = bytearray(self.expected_size)
        self.received_packets = set()
        self.receiving = True
        self.start_time = time.time()
        self.rssi_values = []
        self.snr_values = []
        
        print(f"\n{'='*50}")
        print("Reception Started")
        print(f"{'='*50}")
        print(f"Filename: {self.filename}")
        print(f"Expected size: {self.expected_size} bytes")
        print(f"Expected packets: {self.expected_packets}")
        
        return True
        
    def _process_data_packet(self, data, rssi, snr):
        """Process DATA packet."""
        if not self.receiving or len(data) < 9:
            return False
            
        seq_num = struct.unpack('>H', data[3:5])[0]
        total = struct.unpack('>H', data[5:7])[0]
        chunk_len = struct.unpack('>H', data[7:9])[0]
        chunk_data = data[9:9+chunk_len]
        
        if seq_num not in self.received_packets:
            # Calculate position in buffer
            chunk_size = (self.expected_size + self.expected_packets - 1) // self.expected_packets
            start_pos = seq_num * chunk_size
            end_pos = min(start_pos + len(chunk_data), self.expected_size)
            
            # Store data
            self.image_buffer[start_pos:end_pos] = chunk_data[:end_pos-start_pos]
            self.received_packets.add(seq_num)
            
            # Record signal quality
            self.rssi_values.append(rssi)
            self.snr_values.append(snr)
            
            # Progress update
            progress = len(self.received_packets) / self.expected_packets * 100
            if len(self.received_packets) % 10 == 0:
                print(f"Progress: {len(self.received_packets)}/{self.expected_packets} "
                      f"({progress:.1f}%) - RSSI: {rssi} dBm, SNR: {snr:.1f} dB")
                      
        return True
        
    def _process_end_packet(self, data):
        """Process END packet and save image."""
        if not self.receiving:
            return False
            
        self.receiving = False
        total_time = time.time() - self.start_time
        
        # Calculate statistics
        prr = len(self.received_packets) / self.expected_packets * 100
        avg_rssi = sum(self.rssi_values) / len(self.rssi_values) if self.rssi_values else 0
        avg_snr = sum(self.snr_values) / len(self.snr_values) if self.snr_values else 0
        
        # Decode base64 data
        try:
            decoded_data = base64.b64decode(bytes(self.image_buffer))
            
            # Save the image
            output_path = self.output_dir / self.filename
            with open(output_path, 'wb') as f:
                f.write(decoded_data)
                
            # Verify it's a valid image
            img = Image.open(output_path)
            img.verify()
            
            print(f"\n{'='*50}")
            print("Reception Complete!")
            print(f"{'='*50}")
            print(f"Image saved: {output_path}")
            print(f"Decoded size: {len(decoded_data)} bytes")
            print(f"Packets received: {len(self.received_packets)}/{self.expected_packets}")
            print(f"Packet Reception Rate: {prr:.2f}%")
            print(f"Average RSSI: {avg_rssi:.1f} dBm")
            print(f"Average SNR: {avg_snr:.1f} dB")
            print(f"Total time: {total_time:.2f} seconds")
            print(f"{'='*50}\n")
            
            return True
            
        except Exception as e:
            print(f"Error decoding/saving image: {e}")
            
            # Save raw data for debugging
            debug_path = self.output_dir / f"debug_{self.filename}.bin"
            with open(debug_path, 'wb') as f:
                f.write(bytes(self.image_buffer))
            print(f"Raw data saved for debugging: {debug_path}")
            
            return False
            
    def start_receiving(self):
        """Start continuous receive mode."""
        print("\nStarting receiver in continuous mode...")
        print("Waiting for image transmission...")
        print("Press Ctrl+C to stop\n")
        
        # Set continuous receive mode
        self._write_register(REG_OP_MODE, MODE_RXCONTINUOUS | MODE_LONG_RANGE)
        
        try:
            while True:
                packet, rssi, snr = self._receive_packet()
                
                if packet is None:
                    time.sleep(0.01)
                    continue
                    
                # Verify sync bytes
                if len(packet) < 3 or packet[0] != 0xAA or packet[1] != 0x55:
                    continue
                    
                # Verify CRC
                if not self._verify_crc(packet):
                    print("CRC error, packet discarded")
                    continue
                    
                packet_type = packet[2]
                
                if packet_type == PKT_START:
                    self._process_start_packet(packet)
                elif packet_type == PKT_DATA:
                    self._process_data_packet(packet, rssi, snr)
                elif packet_type == PKT_END:
                    self._process_end_packet(packet)
                    print("\nWaiting for next image...")
                    
        except KeyboardInterrupt:
            print("\nReceiver stopped")
            
    def cleanup(self):
        """Clean up resources."""
        if self.spi:
            self.spi.close()
        GPIO.cleanup()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='LoRa Image Receiver')
    parser.add_argument('--output', '-o', default='./received_images',
                        help='Output directory for received images')
    args = parser.parse_args()
    
    receiver = None
    try:
        receiver = LoRaReceiver(args.output)
        receiver.start_receiving()
    except Exception as e:
        print(f"Error: {e}")
        return 1
    finally:
        if receiver:
            receiver.cleanup()
    return 0


if __name__ == '__main__':
    exit(main())
