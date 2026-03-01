# Anaconda Prompt:

cd /d E:\GitHub\Comic-Panel-Extractor
python backend/main.py

# cmd:

cd /d E:\GitHub\Comic-Panel-Extractor
cd frontend
npm run dev -- --host


# Anaconda Prompt for exe:

cd /d E:\GitHub\Comic-Panel-Extractor
pyinstaller --clean --onefile --windowed desktop_app.py


conda create -n comic_env python=3.12 -y
conda activate comic_env
pip install pyinstaller PyMuPDF opencv-python==4.9.0.80 "numpy<2"
pyinstaller --clean --onefile --windowed desktop_app.py
pyinstaller --clean --onefile --windowed --name "Comic-Panel-Extractor_Win64" desktop_app.py
pyinstaller --clean --onefile --windowed --name "Comic-Panel-Extractor_Win64" --icon="images/icon.ico" --add-data "images/banner_col.png;images" desktop_app.py
pyinstaller --clean --onefile --windowed --name "Comic-Panel-Extractor_Win64" --icon="images/icon.ico" --add-data "images/banner_col.png;images" --add-data "images/icon.ico;images" desktop_app.py