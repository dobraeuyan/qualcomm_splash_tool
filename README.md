# Qualcomm Splash Tool

A simple, lightweight Python toolkit to extract and repack `splash.img` (boot logo|splash image) files for old Qualcomm Snapdragon devices. 

This tool supports the **RLE24** compression algorithm used in modern Qualcomm splash images and handles multiple image blocks automatically.

## Features

* **Extractor:** Scans raw `.img` files, detects `SPLASH!!` magic headers, decodes RLE24 compression, and exports images to PNG.
* **Packer:** Compresses PNG images using RLE24 (or RAW), generates the correct headers, and creates a flashable `splash.img`.
* **Smart Alignment:** Handles block alignment and padding automatically.

## Requirements

* Python 3.x
* Pillow (Python Imaging Library)
