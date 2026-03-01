import os
import tempfile
import shutil
import zipfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import fitz  # PyMuPDF
import cv2
import numpy as np

def detect_panels(image_path):
    img = cv2.imread(image_path)
    if img is None: return []
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY_INV)
    kernel = np.ones((3,3), np.uint8)
    dilated = cv2.dilate(thresh, kernel, iterations=1)
    contours, _ = cv2.findContours(dilated, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    
    raw_boxes = []
    height, width = img.shape[:2]
    page_area = width * height
    
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        area = w * h
        if 0.02 * page_area < area < 0.60 * page_area:
            raw_boxes.append([x, y, w, h, area])
            
    raw_boxes.sort(key=lambda b: b[4], reverse=True)
    filtered_boxes = []
    for box in raw_boxes:
        x1, y1, w1, h1, area1 = box
        is_inside = False
        for fbox in filtered_boxes:
            x2, y2, w2, h2, area2 = fbox
            ix_min, iy_min = max(x1, x2), max(y1, y2)
            ix_max, iy_max = min(x1+w1, x2+w2), min(y1+h1, y2+h2)
            if ix_max > ix_min and iy_max > iy_min:
                if (ix_max - ix_min) * (iy_max - iy_min) > 0.70 * area1:
                    is_inside = True
                    break
        if not is_inside:
            filtered_boxes.append(box)
    
    final_panels = []
    for box in filtered_boxes:
        x, y, w, h, _ = box
        final_panels.append({
            "x": max(0, x - 10), "y": max(0, y - 10), 
            "width": min(width, w + 20), "height": min(height, h + 20)
        })
    
    final_panels.sort(key=lambda p: (p['y'] // 150, p['x']))
    return final_panels

def process_comic(input_path, output_path, status_var, window):
    try:
        # Create a temporary hidden folder that cleans itself up automatically
        with tempfile.TemporaryDirectory() as temp_dir:
            extract_dir = os.path.join(temp_dir, "pages")
            output_dir = os.path.join(temp_dir, "panels")
            os.makedirs(extract_dir)
            os.makedirs(output_dir)

            status_var.set("Status: Extracting pages at 300 DPI... (This takes a moment)")
            window.update()

            if input_path.lower().endswith('.cbz'):
                with zipfile.ZipFile(input_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
            elif input_path.lower().endswith('.pdf'):
                pdf_document = fitz.open(input_path)
                for page_num in range(len(pdf_document)):
                    page = pdf_document.load_page(page_num)
                    pix = page.get_pixmap(dpi=300)
                    pix.save(os.path.join(extract_dir, f"page_{page_num:03d}.png"))

            valid_exts = ('.png', '.jpg', '.jpeg', '.webp')
            extracted_files = sorted([os.path.join(extract_dir, f) for f in os.listdir(extract_dir) if f.lower().endswith(valid_exts)])

            total_pages = len(extracted_files)
            panel_counter = 0

            for page_idx, img_file in enumerate(extracted_files):
                status_var.set(f"Status: AI Cropping Page {page_idx + 1} of {total_pages}...")
                window.update()

                img = cv2.imread(img_file)
                if img is None: continue

                # Save Full Page
                full_page_filename = f"{panel_counter:04d}_Page_{page_idx:03d}_Full.jpg"
                cv2.imwrite(os.path.join(output_dir, full_page_filename), img)
                panel_counter += 1

                # Detect and Save Panels
                panels = detect_panels(img_file)
                for p_idx, panel in enumerate(panels):
                    x, y, w, h = panel['x'], panel['y'], panel['width'], panel['height']
                    cropped_img = img[y:y+h, x:x+w]
                    panel_filename = f"{panel_counter:04d}_Page_{page_idx:03d}_Panel_{p_idx+1:02d}.jpg"
                    cv2.imwrite(os.path.join(output_dir, panel_filename), cropped_img)
                    panel_counter += 1

            status_var.set("Status: Zipping final mobile comic...")
            window.update()

            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for root, _, files in os.walk(output_dir):
                    for f in files:
                        zipf.write(os.path.join(root, f), arcname=f)

            status_var.set("Status: Ready.")
            messagebox.showinfo("Success!", f"Comic successfully converted and saved to:\n{output_path}")

    except Exception as e:
        status_var.set("Status: Error occurred.")
        messagebox.showerror("Error", f"An error occurred:\n{str(e)}")
    finally:
        btn_select.config(state=tk.NORMAL)

def select_file():
    input_path = filedialog.askopenfilename(
        title="Select a Comic File",
        filetypes=[("Comic Files", "*.pdf *.cbz")]
    )
    if not input_path: return

    # Suggest a save location and name
    default_out = input_path.rsplit('.', 1)[0] + "_Mobile.cbz"
    output_path = filedialog.asksaveasfilename(
        title="Save Converted Comic As...",
        initialfile=os.path.basename(default_out),
        defaultextension=".cbz",
        filetypes=[("CBZ File", "*.cbz")]
    )
    if not output_path: return

    btn_select.config(state=tk.DISABLED)
    status_var.set("Status: Starting conversion engine...")
    
    # Run the heavy math in a background thread so the window doesn't freeze
    threading.Thread(target=process_comic, args=(input_path, output_path, status_var, root), daemon=True).start()

# --- Build the Windows UI ---
import sys

# Helper function so the .exe can find the bundled images
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

root = tk.Tk()
root.title("AI Comic Panel Extractor")

root.geometry("600x520") 
root.eval('tk::PlaceWindow . center') 

try:
    icon_path = resource_path(os.path.join("images", "icon.ico"))
    root.iconbitmap(icon_path)
except Exception as e:
    print(f"Icon not found: {e}")

# Load and place the logo image 
try:
    img_path = resource_path(os.path.join("images", "banner_col.png"))
    logo_img = tk.PhotoImage(file=img_path)
    root.logo_img = logo_img 
    tk.Label(root, image=logo_img).pack(pady=(15, 0))
except Exception as e:
    print(f"Banner not found: {e}")

# Header Section
tk.Label(root, text="AI Comic Panel Extractor", font=("Arial", 16, "bold")).pack(pady=(20, 0))

# Description Section
info_frame = tk.Frame(root)
info_frame.pack(fill=tk.X, padx=40)

tk.Label(info_frame, text="Key Description:", font=("Arial", 10, "bold"), anchor="w").pack(fill=tk.X)
desc_text = "• A computer vision tool to automatically process .cbz and .pdf files.\n" \
            "• Detects individual comic panels using AI and extracts them into .cbz.\n" \
            "• Converts unmapped pages into a panel-by-panel images for mobile."
tk.Label(info_frame, text=desc_text, font=("Arial", 10), justify=tk.LEFT, anchor="w").pack(fill=tk.X, pady=(5, 15))

# Action Section
action_frame = tk.Frame(root)
action_frame.pack(pady=10)

tk.Label(action_frame, text="Select a PDF/CBZ comic to generate a mobile-optimized CBZ file:", font=("Arial", 10)).pack(pady=5)
btn_select = tk.Button(action_frame, text="Select Comic File", font=("Arial", 12, "bold"), bg="#4CAF50", fg="white", command=select_file, width=25)
btn_select.pack(pady=5)

status_var = tk.StringVar()
status_var.set("Status: Ready.")
tk.Label(action_frame, textvariable=status_var, font=("Arial", 9, "bold"), fg="#2196F3").pack(pady=5)

# Footer / Citation Section
footer_frame = tk.Frame(root)
footer_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)

tk.Frame(footer_frame, height=1, bg="#ddd").pack(fill=tk.X, pady=(0, 10)) # Subtle divider line
tk.Label(footer_frame, text="Version: 1.0 (March 2026)", font=("Arial", 8), fg="gray").pack()
tk.Label(footer_frame, text="Karim, ME. (2026). AI Comic Panel Extractor. GitHub. https://github.com/ehsanx/Comic-Panel-Extractor", font=("Arial", 8), fg="gray", wraplength=550, justify=tk.CENTER).pack()

root.mainloop()