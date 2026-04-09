FROM python:3.12-slim

# Node.js 20
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs

# LibreOffice (PDF) + poppler (thumbnails) + gcc (soffice shim)
RUN apt-get install -y --no-install-recommends \
    libreoffice-writer poppler-utils gcc \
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
