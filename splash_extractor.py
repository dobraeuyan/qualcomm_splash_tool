import sys
import struct
import os
import argparse

try:
    from PIL import Image
except ImportError:
    print("Error: The 'Pillow' library is required. Please install it using: pip install pillow")
    sys.exit(1)

def decode_rle24(data, width, height):
    """
    Decodes Qualcomm RLE24 compressed data into raw pixel bytes.
    Format: BGR color space.
    """
    total_pixels = width * height
    decoded = bytearray()
    data_iter = iter(data)
    pixels_processed = 0
    
    try:
        while pixels_processed < total_pixels:
            # Read control byte
            val = next(data_iter)
            
            if val >= 128:
                # REPEAT BLOCK:
                # If val >= 128, it means a pixel repeats (val - 127) times.
                count = val - 127
                b = next(data_iter)
                g = next(data_iter)
                r = next(data_iter)
                decoded.extend([b, g, r] * count)
            else:
                # RAW BLOCK:
                # If val < 128, read (val + 1) pixels directly.
                count = val + 1
                for _ in range(count):
                    b = next(data_iter)
                    g = next(data_iter)
                    r = next(data_iter)
                    decoded.extend([b, g, r])
            
            pixels_processed += count

    except StopIteration:
        # End of stream reached gracefully
        pass
        
    return bytes(decoded)

def scan_and_extract(input_file, output_dir):
    if not os.path.exists(input_file):
        print(f"Error: Input file '{input_file}' not found.")
        return

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created output directory: {output_dir}")

    print(f"Loading '{input_file}' into memory...")
    try:
        with open(input_file, 'rb') as f:
            data = f.read()
    except MemoryError:
        print("Error: File is too large to load into RAM.")
        return

    magic = b'SPLASH!!'
    offset = 0
    img_count = 0
    total_len = len(data)

    print(f"Total size: {total_len} bytes. Scanning for headers...")

    while offset < total_len:
        # 1. Search for the magic signature
        found_at = data.find(magic, offset)
        
        if found_at == -1:
            break # No more signatures found
        
        img_count += 1
        print(f"\n[Image #{img_count}] Found at offset HEX: {hex(found_at)}")

        # 2. Read the header (512 bytes)
        header_end = found_at + 512
        if header_end > total_len:
            print("   -> Warning: Header truncated at end of file.")
            break
            
        header_block = data[found_at : header_end]

        # 3. Parse Metadata (Little Endian)
        try:
            width = struct.unpack('<I', header_block[8:12])[0]
            height = struct.unpack('<I', header_block[12:16])[0]
            img_type = header_block[16] # 1 = RLE Compressed, 0 = RAW
            blocks = struct.unpack('<I', header_block[20:24])[0]
            
            type_str = "RLE24" if img_type == 1 else "RAW"
            print(f"   Info: {width}x{height} | Type: {type_str} | Blocks: {blocks}")
            
            # Calculate payload boundaries
            payload_size = blocks * 512
            payload_start = header_end
            payload_end = payload_start + payload_size
            
            if payload_end > total_len:
                print("   -> Warning: Payload size exceeds file size. Extracting partial data...")
                payload_end = total_len

            payload_data = data[payload_start : payload_end]

            # 4. Process Image Data
            rgb_data = b''
            if img_type == 1:
                rgb_data = decode_rle24(payload_data, width, height)
            else:
                # For RAW images, size is W * H * 3 bytes
                raw_real_size = width * height * 3
                rgb_data = payload_data[:raw_real_size]

            # 5. Save as PNG
            # Note: Source data is usually BGR, so we tell Pillow to read 'BGR'
            filename = os.path.join(output_dir, f"img_{img_count:02d}_{width}x{height}.png")
            img = Image.frombytes('RGB', (width, height), rgb_data, 'raw', 'BGR')
            img.save(filename)
            print(f"   -> Saved: {filename}")

            # 6. Update Offset
            # Jump past the payload to avoid false positives inside image data
            offset = payload_end

        except Exception as e:
            print(f"   -> Error processing image: {e}")
            offset = found_at + 1

    if img_count == 0:
        print("\nNo valid images found with signature 'SPLASH!!'.")
    else:
        print(f"\nExtraction complete. {img_count} images extracted to '{output_dir}'.")

def main():
    parser = argparse.ArgumentParser(description="Extract images from Qualcomm splash.img files.")
    parser.add_argument("input_file", help="Path to the source .img file")
    args = parser.parse_args()
    
    output_folder = os.path.splitext(os.path.basename(args.input_file))[0] + "_extracted"
    scan_and_extract(args.input_file, output_folder)

if __name__ == "__main__":
    main()
