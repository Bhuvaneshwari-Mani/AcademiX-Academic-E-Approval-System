import os
from django.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = ['.pdf', '.doc', '.docx', '.ppt', '.pptx', '.jpg', '.jpeg', '.png']
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB

DANGEROUS_EXTENSIONS = [
    '.exe', '.bat', '.cmd', '.sh', '.bash', '.php', '.py', '.js',
    '.vbs', '.msi', '.com', '.scr', '.pif', '.jar', '.dll', '.bin'
]


def validate_academic_file(file):
    if not file:
        raise ValidationError("Please select a file to upload.")

    ext = os.path.splitext(file.name)[1].lower()

    if ext in DANGEROUS_EXTENSIONS:
        raise ValidationError(f"Security Alert: Executable or script file type '{ext}' is strictly prohibited.")

    if ext not in ALLOWED_EXTENSIONS:
        allowed_str = ", ".join(ALLOWED_EXTENSIONS)
        raise ValidationError(f"Unsupported file format '{ext}'. Allowed formats: {allowed_str}")

    if file.size > MAX_FILE_SIZE_BYTES:
        size_mb = file.size / (1024 * 1024)
        raise ValidationError(f"File size exceeds 25 MB limit (Uploaded file is {size_mb:.1f} MB).")

    return file
