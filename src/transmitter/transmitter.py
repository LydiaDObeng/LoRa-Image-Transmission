#!/usr/bin/env python3
"""
LoRa Image Transmitter

Transmits images over LoRa using SX1276 module with Raspberry Pi.
Supports Base64 encoding and JPEG compression methods.

Author: Lydia Dede Obeng
Institution: Norfolk State University
Thesis: Real-Time Flood Monitoring Using Integrated Digital Twin with LoRa and LoRaWAN

Hardware:
    - Raspberry Pi 4 Model B
    - SX1276 LoRa Module (915 MHz)
    - 5dBi Omnidirectional Antenna (13.8 inches)

License: MIT
"""

import time
import base64
import struct
import argparse
from pathlib import Path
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

# LoRa Configuration
FREQUENCY = 915E6           # 915 MHz for US ISM band
BANDWIDTH = 125000          # 125 kHz
SPREADING_FACTOR = 12       # SF12 for maximum range
CODING_RATE = 5             # 4/5 coding rate
TX_POWER = 17               # dBm
SYNC_WORD = 0x12            # Private network sync word

# GPIO Pin Configuration (BCM numbering)
PIN_RST = 25                # Reset pin
PIN_DIO0 = 4                # DIO0 interrupt pin
PIN_CS = 8                  # SPI Chip Select (CE0)

# Packet Configuration
MAX_PAYLOAD = 250           # Maximum LoRa payload
HEADER_SIZE = 10            # Header overhead
CHUNK_SIZE = MAX_PAYLOAD - HEADER_SIZE  # Actual data per packet
SYNC_BYTES = bytes([0xAA, 0x55])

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
REG_PA_CONFIG = 0x09
REG_FIFO_ADDR_PTR = 0x0D
REG_FIFO_TX_BASE_ADDR = 0x0E
REG_IRQ_FLAGS = 0x12
REG_PAYLOAD_LENGTH = 0x22
REG_MODEM_CONFIG_1 = 0x1D
REG_MODEM_CONFIG_2 = 0x1E
REG_SYMB_TIMEOUT_LSB = 0x1F
REG_MODEM_CONFIG_3 = 0x26
REG_SYNC_WORD = 0x39
REG_DIO_MAPPING_1 = 0x40
REG_VERSION = 0x42

# Operating Modes
MODE_SLEEP = 0x00
MODE_STDBY = 0x01
MODE_TX = 0x03
MODE_RXCONTINUOUS = 0x05
MODE_LONG_RANGE = 0x80


class LoRaTransmitter:
    """LoRa Image Transmitter using SX1276 module."""
    
    def __init__(self):
        """Initialize the LoRa transmitter."""
        self.spi = None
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
        self.spi.open(0, 0)  # Bus 0, Device 0 (CE0)
        self.spi.max_speed_hz = 5000000  # 5 MHz
        self.spi.mode = 0
        
    def _write_register(self, address, value):
        """Write a value to a register."""
        self.spi.xfer2([address | 0x80, value])
        
    def _read_register(self, address):
        """Read a value from a register."""
        response = self.spi.xfer2([address & 0x7F, 0x00])
        return response[1]
        
    def _init_lora(self):
        """Initialize LoRa module with configuration."""
        # Check module version
        version = self._read_register(REG_VERSION)
        if version != 0x12:
            raise RuntimeError(f"Invalid SX1276 version: {hex(version)}")
        print(f"SX1276 detected, version: {hex(version)}")
        
        # Set sleep mode for configuration
        self._write_register(REG_OP_MODE, MODE_SLEEP | MODE_LONG_RANGE)
        time.sleep(0.01)
        
        # Set frequency (915 MHz)
        frf = int((FREQUENCY * (2**19)) / 32E6)
        self._write_register(REG_FRF_MSB, (frf >> 16) & 0xFF)
        self._write_register(REG_FRF_MID, (frf >> 8) & 0xFF)
        self._write_register(REG_FRF_LSB, frf & 0xFF)
        
        # Set TX power
        self._write_register(REG_PA_CONFIG, 0x80 | (TX_POWER - 2))
        
        # Set bandwidth, coding rate, and implicit header
        # BW = 125kHz (0x70), CR = 4/5 (0x02), Explicit header (0x00)
        self._write_register(REG_MODEM_CONFIG_1, 0x72)
        
        # Set spreading factor and CRC
        self._write_register(REG_MODEM_CONFIG_2, (SPREADING_FACTOR << 4) | 0x04)
        
        # Enable low data rate optimization for SF12
        self._write_register(REG_MODEM_CONFIG_3, 0x08)
        
        # Set sync word
        self._write_register(REG_SYNC_WORD, SYNC_WORD)
        
        # Set FIFO base addresses
        self._write_register(REG_FIFO_TX_BASE_ADDR, 0x00)
        
        # Set to standby mode
        self._write_register(REG_OP_MODE, MODE_STDBY | MODE_LONG_RANGE)
        
        print("LoRa module initialized successfully")
        print(f"  Frequency: {FREQUENCY/1E6} MHz")
        print(f"  Spreading Factor: SF{SPREADING_FACTOR}")
        print(f"  Bandwidth: {BANDWIDTH/1000} kHz")
        print(f"  TX Power: {TX_POWER} dBm")
        
    def _send_packet(self, data):
        """Send a single packet over LoRa."""
        # Set standby mode
        self._write_register(REG_OP_MODE, MODE_STDBY | MODE_LONG_RANGE)
        
        # Set FIFO pointer to TX base
        self._write_register(REG_FIFO_ADDR_PTR, 0x00)
        
        # Write data to FIFO
        for byte in data:
            self._write_register(REG_FIFO, byte)
            
        # Set payload length
        self._write_register(REG_PAYLOAD_LENGTH, len(data))
        
        # Clear IRQ flags
        self._write_register(REG_IRQ_FLAGS, 0xFF)
        
        # Set TX mode
        self._write_register(REG_OP_MODE, MODE_TX | MODE_LONG_RANGE)
        
        # Wait for TX done (DIO0 goes high)
        timeout = time.time() + 30  # 30 second timeout
        while GPIO.input(PIN_DIO0) == 0:
            if time.time() > timeout:
                raise TimeoutError("TX timeout")
            time.sleep(0.01)
            
        # Clear IRQ flags
        self._write_register(REG_IRQ_FLAGS, 0xFF)
        
    def _calculate_crc16(self, data):
        """Calculate CRC16 checksum."""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc
        
    def compress_image(self, image_path, method='base64', quality=60):
        """
        Compress an image for transmission.
        
        Args:
            image_path: Path to the image file
            method: 'base64' or 'jpeg'
            quality: JPEG quality (1-100) if using jpeg method
            
        Returns:
            bytes: Compressed image data
        """
        with open(image_path, 'rb') as f:
            original_data = f.read()
            
        original_size = len(original_data)
        print(f"Original image size: {original_size} bytes")
        
        if method == 'jpeg':
            # Load and recompress as JPEG
            img = Image.open(image_path)
            buffer = BytesIO()
            img.save(buffer, format='JPEG', quality=quality, optimize=True)
            compressed_data = buffer.getvalue()
            
            # Then encode as base64 for transmission
            encoded_data = base64.b64encode(compressed_data)
            
            print(f"JPEG compressed: {len(compressed_data)} bytes")
            print(f"Base64 encoded: {len(encoded_data)} bytes")
            print(f"Compression ratio: {original_size/len(compressed_data):.2f}:1")
            
        else:  # base64 only
            encoded_data = base64.b64encode(original_data)
            print(f"Base64 encoded size: {len(encoded_data)} bytes")
            
        return encoded_data
        
    def transmit_image(self, image_path, method='base64', quality=60):
        """
        Transmit an image over LoRa.
        
        Args:
            image_path: Path to the image file
            method: 'base64' or 'jpeg' compression
            quality: JPEG quality if using jpeg method
        """
        print(f"\n{'='*50}")
        print("Starting Image Transmission")
        print(f"{'='*50}")
        print(f"Image: {image_path}")
        print(f"Method: {method}")
        
        # Compress/encode the image
        image_data = self.compress_image(image_path, method, quality)
        total_size = len(image_data)
        
        # Calculate number of packets needed
        total_packets = (total_size + CHUNK_SIZE - 1) // CHUNK_SIZE
        print(f"Total packets to send: {total_packets}")
        
        start_time = time.time()
        packets_sent = 0
        
        # Send START packet
        filename = Path(image_path).name.encode()[:32]
        start_packet = bytearray(SYNC_BYTES)
        start_packet.append(PKT_START)
        start_packet.extend(struct.pack('>I', total_size))  # 4 bytes, big-endian
        start_packet.extend(struct.pack('>H', total_packets))  # 2 bytes
        start_packet.append(len(filename))
        start_packet.extend(filename)
        crc = self._calculate_crc16(start_packet)
        start_packet.extend(struct.pack('>H', crc))
        
        self._send_packet(bytes(start_packet))
        print("START packet sent")
        time.sleep(0.1)
        
        # Send DATA packets
        for i in range(total_packets):
            start_idx = i * CHUNK_SIZE
            end_idx = min(start_idx + CHUNK_SIZE, total_size)
            chunk = image_data[start_idx:end_idx]
            
            # Build data packet
            data_packet = bytearray(SYNC_BYTES)
            data_packet.append(PKT_DATA)
            data_packet.extend(struct.pack('>H', i))  # Sequence number
            data_packet.extend(struct.pack('>H', total_packets))
            data_packet.extend(struct.pack('>H', len(chunk)))
            data_packet.extend(chunk)
            crc = self._calculate_crc16(data_packet)
            data_packet.extend(struct.pack('>H', crc))
            
            self._send_packet(bytes(data_packet))
            packets_sent += 1
            
            # Progress update
            if (i + 1) % 10 == 0 or i == total_packets - 1:
                progress = (i + 1) / total_packets * 100
                elapsed = time.time() - start_time
                print(f"Progress: {i+1}/{total_packets} ({progress:.1f}%) - "
                      f"Elapsed: {elapsed:.1f}s")
                      
            time.sleep(0.05)  # Small delay between packets
            
        # Send END packet
        end_packet = bytearray(SYNC_BYTES)
        end_packet.append(PKT_END)
        end_packet.extend(struct.pack('>I', total_size))
        crc = self._calculate_crc16(end_packet)
        end_packet.extend(struct.pack('>H', crc))
        
        self._send_packet(bytes(end_packet))
        print("END packet sent")
        
        # Calculate statistics
        total_time = time.time() - start_time
        throughput = (total_size * 8) / total_time / 1000  # kbps
        
        print(f"\n{'='*50}")
        print("Transmission Complete!")
        print(f"{'='*50}")
        print(f"Total data: {total_size} bytes")
        print(f"Packets sent: {packets_sent}")
        print(f"Total time: {total_time:.2f} seconds")
        print(f"Throughput: {throughput:.2f} kbps")
        print(f"{'='*50}\n")
        
        return {
            'total_size': total_size,
            'packets_sent': packets_sent,
            'total_time': total_time,
            'throughput': throughput
        }
        
    def cleanup(self):
        """Clean up resources."""
        if self.spi:
            self.spi.close()
        GPIO.cleanup()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='LoRa Image Transmitter')
    parser.add_argument('--image', '-i', required=True, help='Path to image file')
    parser.add_argument('--method', '-m', choices=['base64', 'jpeg'], 
                        default='jpeg', help='Compression method')
    parser.add_argument('--quality', '-q', type=int, default=60,
                        help='JPEG quality (1-100)')
    args = parser.parse_args()
    
    # Verify image exists
    if not Path(args.image).exists():
        print(f"Error: Image not found: {args.image}")
        return 1
        
    transmitter = None
    try:
        transmitter = LoRaTransmitter()
        result = transmitter.transmit_image(args.image, args.method, args.quality)
        return 0
    except KeyboardInterrupt:
        print("\nTransmission cancelled")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1
    finally:
        if transmitter:
            transmitter.cleanup()


if __name__ == '__main__':
    exit(main())
