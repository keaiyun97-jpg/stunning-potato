FROM python:3.12-slim

# Install curl first, then Node.js 20
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# LibreOffice (PDF: writer + impress for PPTX) + poppler (thumbnails)
# + tesseract OCR (Korean + English) for visual QA text detection
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice-writer libreoffice-impress poppler-utils \
    tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng \
    libgl1 libglib2.0-0 \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Fonts
COPY fonts/ /usr/share/fonts/custom/
RUN fc-cache -fv 2>/dev/null || true

WORKDIR /app

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Node deps
COPY package.json package-lock.json ./
RUN npm ci --production

# App code
COPY . .

EXPOSE 8001
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}
