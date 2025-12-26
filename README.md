# Deep OCR CLI

A Python CLI tool to feed images (or PDFs) to Tesseract or the Unstract LLM Whisperer API for high-quality text extraction.

## Setup

1.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

2.  **Configuration:**
    Copy the example environment file and add your API key.
    ```bash
    cp .env.example .env
    # Edit .env and paste your key from https://unstract.com/llm-whisperer/
    ```

## Usage

### Process a single file
```bash
python src/main.py path/to/image.png
```

### Process a folder of images
```bash
python src/main.py path/to/images_folder/
```

### Options
*   `-o` or `--output`: Specify output directory (default: `./output`).
*   `--mode`: `form` (default), `native_text`, `low_cost`, `high_quality`.
*   `--output-mode`: `layout_preserving` (default) or `text`.
*   `--pages`: Pages to extract (e.g. '1-5,7').
*   `--url-input`: Treat input as a URL.
*   `--usage`: Check account usage and exit.
*   `--engine`: `llm-whisperer` (default) or `tesseract`.

### Example
```bash
python src/main.py ./my_invoice.pdf --output ./results --mode form
```

## Tesseract Support
To use the `--engine tesseract` option, you must have Tesseract OCR installed on your system.
*   **Ubuntu/Debian:** `sudo apt-get install tesseract-ocr`
*   **macOS:** `brew install tesseract`
*   **Windows:** Install Tesseract via the pre-built binary installer.

