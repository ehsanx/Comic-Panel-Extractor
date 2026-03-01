import os
import shutil
import uuid
import zipfile
import fitz  # PyMuPDF
import cv2   # OpenCV
import numpy as np
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RUNTIME_DIR = "runtime"
os.makedirs(RUNTIME_DIR, exist_ok=True)

def detect_panels(image_path):
    img = cv2.imread(image_path)
    if img is None:
        return []
    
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
                intersection_area = (ix_max - ix_min) * (iy_max - iy_min)
                if intersection_area > 0.70 * area1:
                    is_inside = True
                    break
        if not is_inside:
            filtered_boxes.append(box)
    
    final_panels = []
    for box in filtered_boxes:
        x, y, w, h, _ = box
        # Slightly more padding for the final mobile crops
        final_panels.append({
            "x": max(0, x - 10), 
            "y": max(0, y - 10), 
            "width": min(width, w + 20), 
            "height": min(height, h + 20)
        })
    
    final_panels.sort(key=lambda p: (p['y'] // 150, p['x']))
    return final_panels

@app.post("/api/convert")
async def convert_comic(file: UploadFile = File(...)):
    filename = file.filename.lower()
    if not (filename.endswith('.cbz') or filename.endswith('.pdf')):
        raise HTTPException(status_code=400, detail="Only .cbz and .pdf files are supported.")

    job_id = str(uuid.uuid4())
    job_dir = os.path.join(RUNTIME_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)

    file_path = os.path.join(job_dir, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    extract_dir = os.path.join(job_dir, "original_pages")
    output_dir = os.path.join(job_dir, "mobile_panels")
    os.makedirs(extract_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. Extract at High Resolution (300 DPI for Pixel 8a)
    if filename.endswith('.cbz'):
        with zipfile.ZipFile(file_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
    elif filename.endswith('.pdf'):
        pdf_document = fitz.open(file_path)
        for page_num in range(len(pdf_document)):
            page = pdf_document.load_page(page_num)
            pix = page.get_pixmap(dpi=300) # UPGRADED FROM 150 TO 300
            img_path = os.path.join(extract_dir, f"page_{page_num:03d}.png")
            pix.save(img_path)

    valid_extensions = ('.png', '.jpg', '.jpeg', '.webp')
    extracted_files = sorted([
        os.path.join(root, f) 
        for root, _, files in os.walk(extract_dir) 
        for f in files if f.lower().endswith(valid_extensions)
    ])

    # 2. Crop and Save the Panels
    panel_counter = 0
    for page_idx, img_file in enumerate(extracted_files):
        img = cv2.imread(img_file)
        if img is None: continue

        # Save the full page first so you can see the whole layout
        full_page_filename = f"{panel_counter:04d}_Page_{page_idx:03d}_Full.jpg"
        cv2.imwrite(os.path.join(output_dir, full_page_filename), img)
        panel_counter += 1

        # Detect and slice out individual panels
        panels = detect_panels(img_file)
        for p_idx, panel in enumerate(panels):
            x, y, w, h = panel['x'], panel['y'], panel['width'], panel['height']
            cropped_img = img[y:y+h, x:x+w]
            
            panel_filename = f"{panel_counter:04d}_Page_{page_idx:03d}_Panel_{p_idx+1:02d}.jpg"
            cv2.imwrite(os.path.join(output_dir, panel_filename), cropped_img)
            panel_counter += 1

    # 3. Zip it all up into a new CBZ
    output_cbz_name = file.filename.rsplit('.', 1)[0] + "_Mobile.cbz"
    output_cbz_path = os.path.join(job_dir, output_cbz_name)
    
    with zipfile.ZipFile(output_cbz_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(output_dir):
            for f in files:
                file_to_zip = os.path.join(root, f)
                zipf.write(file_to_zip, arcname=f)

    # 4. Send the file back to the browser
    return FileResponse(
        path=output_cbz_path, 
        filename=output_cbz_name, 
        media_type='application/zip'
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)