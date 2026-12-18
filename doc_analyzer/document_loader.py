from pypdf import PdfReader
import docx
import os


def load_document(file_path):

    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".pdf":

        reader = PdfReader(file_path)
        page_texts = (page.extract_text() or "" for page in reader.pages)
        return "\n".join(page_texts)

    elif extension == ".docx":

        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])

    else:
        raise ValueError("Unsupported file type")
