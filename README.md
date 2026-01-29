# LoRa Image Transmission System

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi-red)](https://www.raspberrypi.org/)
[![LoRa](https://img.shields.io/badge/LoRa-SX1276-green)](https://www.semtech.com/products/wireless-rf/lora-connect)
[![Python](https://img.shields.io/badge/Python-3.7+-blue)](https://www.python.org/)

> **Master's Thesis Research** | Norfolk State University | December 2024  
> Part of: "Real-Time Flood Monitoring Using Integrated Digital Twin with LoRa and LoRaWAN"

## 📖 Overview

This project implements a **point-to-point image transmission system over LoRa** (Long Range) wireless technology. The system enables transmission of images over long distances (up to **15 km in rural areas**) using low-power, license-free ISM band spectrum (915 MHz for US).

### Why LoRa for Images?

LoRa is traditionally designed for small data packets (sensor readings), but this research explores its capability for image transmission—critical for **flood monitoring** applications where visual confirmation of conditions is needed in remote areas without cellular/WiFi coverage.

### Key Achievements
- ✅ Successfully transmitted images up to **141 KB** over LoRa
- ✅ Achieved **99.5%+ Packet Reception Rate** with Base64 encoding
- ✅ Reduced transmission time by **16%** using JPEG compression
- ✅ Documented Line-of-Sight vs Non-Line-of-Sight performance
- ✅ Analyzed impact of environmental obstacles on transmission

## 🏗️ System Architecture

```
┌─────────────────────┐                              ┌─────────────────────┐
│   TRANSMITTER       │        LoRa Radio Link       │     RECEIVER        │
│                     │  ◄──────────────────────►    │                     │
│  ┌───────────────┐  │      915 MHz ISM Band        │  ┌───────────────┐  │
│  │ Raspberry Pi 4│  │      SF12, BW: 125 kHz       │  │ Raspberry Pi 4│  │
│  │               │  │                              │  │               │  │
│  │  ┌─────────┐  │  │                              │  │  ┌─────────┐  │  │
│  │  │ Camera  │  │  │                              │  │  │ Display │  │  │
│  │  └─────────┘  │  │                              │  │  └─────────┘  │  │
│  └───────┬───────┘  │                              │  └───────┬───────┘  │
│          │          │                              │          │          │
│  ┌───────▼───────┐  │                              │  ┌───────▼───────┐  │
│  │   SX1276      │  │                              │  │   SX1276      │  │
│  │  LoRa Module  │  │                              │  │  LoRa Module  │  │
│  └───────┬───────┘  │                              │  └───────┬───────┘  │
│          │          │                              │          │          │
│  ┌───────▼───────┐  │                              │  ┌───────▼───────┐  │
│  │   5dBi Ant.   │  │                              │  │   8dBi Ant.   │  │
│  │   (13.8 in)   │  │                              │  │   (43.3 in)   │  │
│  └───────────────┘  │                              │  └───────────────┘  │
└─────────────────────┘                              └─────────────────────┘
```

## 📊 Performance Results

### Transmission Time Comparison

| Image Size | Base64 Encoding | JPEG Compression | Time Saved |
|------------|-----------------|------------------|------------|
| 3 KB       | 15 seconds      | 12 seconds       | 20%        |
| 30 KB      | 173 seconds     | 162 seconds      | 6.4%       |
| 72 KB      | 410 seconds     | 178 seconds      | **56.6%**  |
| 141 KB     | 960 seconds     | 805 seconds      | 16.1%      |

### Signal Quality Metrics

| Encoding Method | PRR (%) | Avg RSSI (dBm) | Avg SNR (dB) | BER |
|-----------------|---------|----------------|--------------|-----|
| Base64          | 99.29-99.59 | -112.5 to -113.9 | 9.0-10.4 | 0.000 |
| JPEG            | 87.55-93.14 | -112.2 to -114.7 | 8.2-10.7 | 0.069-0.125 |

### Line-of-Sight Analysis

| Zone | Distance | Obstacle % | Obstacle Type | PRR at 200m |
|------|----------|------------|---------------|-------------|
| A    | 200m     | 28.03%     | Trees         | 92.1%       |
| B    | 200m     | 16.86%     | Trees (LoS)   | **99.8%**   |
| C    | 200m     | 23.79%     | Mixed         | 89.3%       |
| D    | 200m     | 14.10%     | Building      | 84.5%       |
| E    | 200m     | **54.27%** | Buildings     | Failed      |

**Key Finding**: Tree obstacles allow LoRa signals to pass with minimal interference, while buildings cause significant packet loss.

## 📁 Project Structure

```
LoRa-Image-Transmission/
├── README.md
├── LICENSE
├── requirements.txt
├── docs/
│   └── images/
│       ├── system_diagram.png      
│       └── Transmitter_circuit_design.png  
│       └── Receiver_circuit_design.png    
├── src/
│   ├── transmitter/
│   │   └── transmitter.py          # Complete TX code with compression
│   └── receiver/
│       └── receiver.py             # Complete RX code with decoding
└── hardware/
    └── BOM.csv                     # Bill of Materials with purchase links
```

## 🔧 Hardware Requirements

### Components List

| Component | Specification | Quantity | Approx. Cost |
|-----------|--------------|----------|--------------|
| Raspberry Pi 4 Model B | 4GB RAM | 2 | $55 each |
| LoRa SX1276 Module | RFM95W compatible, 915 MHz | 2 | $15 each |
| Antenna (TX) | 915 MHz, 5dBi, 13.8" | 1 | $12 |
| Antenna (RX) | 915 MHz, 8dBi, 43.3" | 1 | $25 |
| SMA Cables | U.FL to SMA | 2 | $8 |
| Camera Module | Raspberry Pi Camera V2 (optional) | 1 | $25 |
| MicroSD Card | 32GB Class 10 | 2 | $10 each |
| Power Supply | 5V 3A USB-C | 2 | $10 each |

**Total Estimated Cost**: ~$250

### Pin Connections (Raspberry Pi to SX1276)

| SX1276 Pin | Raspberry Pi Pin | GPIO | Description |
|------------|------------------|------|-------------|
| VCC        | Pin 17           | 3.3V | Power (3.3V ONLY!) |
| GND        | Pin 20           | GND  | Ground |
| SCK        | Pin 23           | GPIO 11 | SPI Clock |
| MISO       | Pin 21           | GPIO 9  | SPI Data Out |
| MOSI       | Pin 19           | GPIO 10 | SPI Data In |
| NSS        | Pin 24           | GPIO 8  | Chip Select |
| RST        | Pin 22           | GPIO 25 | Reset |
| DIO0       | Pin 7            | GPIO 4  | Interrupt |

⚠️ **WARNING**: The SX1276 operates at 3.3V. Connecting to 5V will damage the module!

## 🚀 Quick Start

### 1. Hardware Setup
Follow the wiring diagram in `hardware/wiring_diagrams/` to connect your SX1276 module.

### 2. Install Dependencies

```bash
# Clone the repository
git clone https://github.com/LydiaDObeng/LoRa-Image-Transmission.git
cd LoRa-Image-Transmission

# Install Python dependencies
pip install -r requirements.txt

# Enable SPI on Raspberry Pi
sudo raspi-config
# Navigate to: Interface Options → SPI → Enable
```

### 3. Configure LoRa Parameters

Edit `src/common/lora_config.py`:

```python
# LoRa Configuration
FREQUENCY = 915E6        # 915 MHz (US) or 868E6 (EU)
BANDWIDTH = 125000       # 125 kHz
SPREADING_FACTOR = 12    # SF12 for maximum range
CODING_RATE = 5          # 4/5 coding rate
TX_POWER = 17            # dBm (max 20)

# Packet Configuration
MAX_PAYLOAD = 250        # bytes per packet
CHUNK_SIZE = 200         # image data per packet
```

### 4. Run the System

**On the Receiver (start first):**
```bash
cd src/receiver
python receiver.py
```

**On the Transmitter:**
```bash
cd src/transmitter
python transmitter.py --image path/to/image.jpg --compression jpeg
```

## 📡 Transmission Protocol

### Packet Structure

```
┌────────────────┬────────────────┬────────────────┬──────────────────┐
│  HEADER (10B)  │  SEQUENCE (2B) │  TOTAL (2B)    │  PAYLOAD (≤236B) │
└────────────────┴────────────────┴────────────────┴──────────────────┘

Header Format:
- Bytes 0-1: Sync bytes (0xAA, 0x55)
- Byte 2: Packet type (START=0x01, DATA=0x02, END=0x03, ACK=0x04)
- Bytes 3-6: Total image size (4 bytes, big-endian)
- Bytes 7-8: CRC16 checksum
```

### Compression Methods

#### Base64 Encoding
- **Use case**: Maximum reliability, lossless transmission
- **Overhead**: ~33% size increase
- **PRR**: 99.3-99.6%
- **Best for**: Small images, critical data

#### JPEG Compression
- **Use case**: Faster transmission, acceptable quality loss
- **Compression**: Up to 56% reduction in transmission time
- **PRR**: 87.5-93.1%
- **Best for**: Larger images, time-sensitive applications

## 🔬 Technical Deep Dive

### LoRa Parameters Impact

| Parameter | Value | Effect |
|-----------|-------|--------|
| **Spreading Factor** | SF12 | Maximum range (~15km), slowest speed |
| **Bandwidth** | 125 kHz | Good balance of range and speed |
| **Coding Rate** | 4/5 | Minimum overhead, faster transmission |
| **TX Power** | 17 dBm | High power for long range |

### Fresnel Zone Considerations

For optimal transmission, maintain **40% Fresnel zone clearance**:

```
Fresnel Radius = √(n × λ × d1 × d2 / (d1 + d2))

Where:
- n = Fresnel zone number (usually 1)
- λ = wavelength (0.328m at 915 MHz)
- d1, d2 = distances to transmitter and receiver
```

**Recommendation**: Place receiver antenna higher than transmitter to avoid obstacles through antenna tilt.

## 🌐 Applications

- **Flood Monitoring**: Capture and transmit flood images from remote areas
- **Wildlife Cameras**: Long-range image transmission for conservation
- **Agricultural Monitoring**: Crop condition images from rural fields
- **Security**: Remote surveillance without cellular infrastructure
- **Disaster Response**: Emergency image communication

## 📚 Research Publication

This project is part of the Master's thesis:

> **"Real-Time Flood Monitoring Using Integrated Digital Twin with LoRa and LoRaWAN"**  
> Lydia Dede Obeng  
> Norfolk State University, December 2024  
> Advisor: Dr. Renny Fernandez

### Citation

```bibtex
@mastersthesis{obeng2024floodmonitoring,
  author  = {Obeng, Lydia Dede},
  title   = {Real-Time Flood Monitoring Using Integrated Digital Twin with LoRa and LoRaWAN},
  school  = {Norfolk State University},
  year    = {2024},
  month   = {December},
  address = {Norfolk, VA}
}
```

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/improvement`)
3. Commit changes (`git commit -m 'Add improvement'`)
4. Push to branch (`git push origin feature/improvement`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file.

## 👤 Author

**Lydia Dede Obeng**
- 🎓 M.S. Electronics Engineering, Norfolk State University
- 🎓 PhD Candidate, University of Arizona
- 💼 [LinkedIn](https://www.linkedin.com/in/lydia-obeng/)
- 🐙 [GitHub](https://github.com/LydiaDObeng)
- 🌐 [Portfolio](https://lydiadobeng.github.io)

## 🙏 Acknowledgments

- Dr. Renny Fernandez (Thesis Advisor)
- Norfolk State University Department of Engineering
- Elizabeth River Project collaboration

---

⭐ **If this project helped your research, please star the repository!**
