"""Create a sample contacts.xlsx file for GhostDesk demo."""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

wb = Workbook()
ws = wb.active
ws.title = "Contacts"

# Headers
headers = ["Name", "Email", "Department", "Status"]
ws.append(headers)

# Sample data
contacts = [
    ("Harsh Makwana", "harsh@example.com", "MCA"),
    ("Arhaan Shetty", "arhaan@example.com", "MCA"),
    ("Adrian Vinod", "adrian@example.com", "MCA"),
    ("Priya Sharma", "priya.sharma@example.com", "MCA"),
    ("Rahul Desai", "rahul.desai@example.com", "MCA"),
    ("Neha Patel", "neha.patel@example.com", "MCA"),
    ("Amit Joshi", "amit.joshi@example.com", "MCA"),
    ("Sneha Kulkarni", "sneha.kulkarni@example.com", "MCA"),
]

for contact in contacts:
    ws.append((*contact, "Pending"))

# Format header row: bold + light blue fill
header_font = Font(bold=True)
header_fill = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")

for cell in ws[1]:
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal="center")

# Set column widths
ws.column_dimensions["A"].width = 20  # Name
ws.column_dimensions["B"].width = 30  # Email
ws.column_dimensions["C"].width = 15  # Department

from pathlib import Path
import shutil
from backend.automation.desktop import get_system_path
output_path = Path(__file__).resolve().parent / "contacts.xlsx"
wb.save(output_path)
desktop = Path(get_system_path("desktop")) / "contacts.xlsx"
if not desktop.exists():
    shutil.copy2(output_path, desktop)
    print(f"Created desktop sample: {desktop}")
else:
    print("Existing Desktop contacts.xlsx preserved; safe sample is in demo/contacts.xlsx")
print(f"Created: {output_path}")
