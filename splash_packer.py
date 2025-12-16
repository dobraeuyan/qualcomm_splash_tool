import sys
import struct
import os
import glob
import argparse

try:
    from PIL import Image
except ImportError:
    print("Error: The 'Pillow' library is required. Please install it using: pip install pillow")
    sys.exit(1)

# ==========================================
# RLE24 Compression Logic
# ==========================================
def compress_rle24(img_data, width, height):
    """
    Compresses raw BGR data using Qualcomm's RLE24 algorithm.
    Returns bytes.
    """
    # Convert image data to a list of (B, G, R) tuples
    pixels = list(img_data.getdata())
    total_pixels = len(pixels)
    
    output = bytearray()
    i = 0
    
    while i < total_pixels:
        # 1. Attempt to find a REPEAT run
        run_len = 1
        # Max run length is 128 pixels (control byte limit)
        while (i + run_len < total_pixels) and (run_len < 128) and (pixels[i] == pixels[i + run_len]):
            run_len += 1
            
        if run_len > 1:
            # Create Repeat Block
            # Control Byte: 127 + count (e.g., 2 pixels = 129)
            output.append(127 + run_len)
            b, g, r = pixels[i]
            output.extend([b, g, r])
            i += run_len
            continue
            
        # 2. Attempt to find a RAW run
        raw_len = 0
        # Stop at 128 pixels or if we hit a repeating sequence
        while (i + raw_len < total_pixels) and (raw_len < 128):
            # Check ahead to see if a repeat run starts here
            if (i + raw_len + 1 < total_pixels) and (pixels[i + raw_len] == pixels[i + raw_len + 1]):
                break
            raw_len += 1
            
        if raw_len > 0:
            # Create Raw Block
            # Control Byte: count - 1 (e.g., 1 pixel = 0)
            output.append(raw_len - 1)
            for j in range(raw_len):
                b, g, r = pixels[i + j]
                output.extend([b, g, r])
            i += raw_len

    return bytes(output)

# ==========================================
# Header Generation
# ==========================================
def create_header(width, height, is_compressed, data_length):
    """
    Creates the 512-byte header required for each image block.
    """
    header = bytearray(512)
    
    # 1. Magic Signature
    header[0:8] = b'SPLASH!!'
    
    # 2. Dimensions (Little Endian)
    header[8:12] = struct.pack('<I', width)
    header[12:16] = struct.pack('<I', height)
    
    # 3. Type (1 = RLE24, 0 = RAW)
    header[16] = 1 if is_compressed else 0
    
    # 4. Block count (Payload size divided by 512, rounded up)
    blocks = (data_length + 511) // 512
    header[20:24] = struct.pack('<I', blocks)
    
    return header

# ==========================================
# Main Repack Logic
# ==========================================
def pack_images(input_folder, output_file, start_padding=0):
    # Find all PNGs and sort them naturally
    # Sorting ensures img_01 is packed before img_02
    files = sorted(glob.glob(os.path.join(input_folder, "*.png")))
    
    if not files:
        print(f"Error: No PNG files found in directory '{input_folder}'")
        return

    print(f"Found {len(files)} images. Starting repack process...")
    print(f"Target Output: {output_file}")
    
    if start_padding > 0:
        print(f"Applying initial padding: {start_padding} bytes")

    try:
        with open(output_file, 'wb') as f:
            # Write initial padding if requested (useful for specific partition alignments)
            f.write(b'\x00' * start_padding)

            for img_path in files:
                try:
                    img = Image.open(img_path).convert("RGB")
                    width, height = img.size
                    
                    print(f" -> Processing: {os.path.basename(img_path)} ({width}x{height})")
                    
                    # Convert RGB (Standard) to BGR (Qualcomm requirement)
                    r, g, b = img.split()
                    bgr_img = Image.merge("RGB", (b, g, r))
                    
                    # Compress data
                    payload = compress_rle24(bgr_img, width, height)
                    payload_len = len(payload)
                    
                    # Calculate alignment padding for 512-byte blocks
                    blocks = (payload_len + 511) // 512
                    aligned_size = blocks * 512
                    padding_needed = aligned_size - payload_len
                    
                    # Generate and Write Header
                    header = create_header(width, height, is_compressed=True, data_length=payload_len)
                    f.write(header)
                    
                    # Write Data Payload
                    f.write(payload)
                    
                    # Write Block Padding (zeros)
                    f.write(b'\x00' * padding_needed)
                    
                except Exception as e:
                    print(f"Error processing {img_path}: {e}")
                    return

        print("\n[Success] New splash image created successfully!")
        print(f"Total file size: {os.path.getsize(output_file)} bytes")
        
    except IOError as e:
        print(f"Error writing to file: {e}")

def main():
    parser = argparse.ArgumentParser(description="Pack PNG images into a Qualcomm splash.img file.")
    parser.add_argument("input_folder", help="Folder containing PNG images")
    parser.add_argument("output_file", help="Name of the output file (e.g., splash.img)")
    parser.add_argument("--padding", type=int, default=0, help="Initial padding bytes (default: 0)")
    
    args = parser.parse_args()
    
    pack_images(args.input_folder, args.output_file, args.padding)

if __name__ == "__main__":
    main()
