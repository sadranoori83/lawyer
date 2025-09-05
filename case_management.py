import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sqlite3
import os
import webbrowser
import platform
import shutil
from googleapiclient.discovery import build
from google.oauth2 import service_account
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
import io

class CaseManagementApp:
    def __init__(self, root):
        self.root = root
        self.root.title("سامانه مدیریت اسناد پرونده")
        self.root.geometry("600x400")

        # Initialize SQLite database
        self.conn = sqlite3.connect("case_management.db")
        self.create_tables()

        # Base directory for storing uploaded files locally
        self.file_dir = os.path.join(os.getcwd(), "case_files")
        if not os.path.exists(self.file_dir):
            os.makedirs(self.file_dir)

        # Google Drive setup
        self.drive_service = self.setup_google_drive()

        # Google Drive folder ID (replace with your actual folder ID)
        self.drive_folder_id = 'your_google_drive_folder_id_here'  # Change this to your Drive folder ID

        # Case Number Entry
        tk.Label(root, text="شماره پرونده:", font=("Arial", 12)).pack(pady=10)
        self.case_entry = tk.Entry(root, font=("Arial", 12))
        self.case_entry.pack()

        # License Code Entry
        tk.Label(root, text="کد لایسنس:", font=("Arial", 12)).pack(pady=10)
        self.license_entry = tk.Entry(root, font=("Arial", 12))
        self.license_entry.pack()

        # Search and Create Buttons
        tk.Button(root, text="جستجو", font=("Arial", 12), command=self.search_case).pack(pady=5)
        tk.Button(root, text="ایجاد پرونده جدید", font=("Arial", 12), command=self.create_case).pack(pady=5)

        # File Listbox
        self.file_listbox = tk.Listbox(root, width=50, height=10, font=("Arial", 12))
        self.file_listbox.pack(pady=10)
        self.file_listbox.bind('<<ListboxSelect>>', self.open_file)

        # Buttons for file operations
        tk.Button(root, text="افزودن فایل", font=("Arial", 12), command=self.add_file).pack(pady=5)
        tk.Button(root, text="حذف فایل", font=("Arial", 12), command=self.delete_file).pack(pady=5)

        # Current case number
        self.current_case = None

    def setup_google_drive(self):
        # Path to your service account key JSON file
        SERVICE_ACCOUNT_FILE = 'credentials.json'  # Replace with your service account key file path
        SCOPES = ['https://www.googleapis.com/auth/drive']

        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        return build('drive', 'v3', credentials=credentials)

    def create_tables(self):
        cursor = self.conn.cursor()
        # Create cases table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cases (
                case_number TEXT PRIMARY KEY,
                license_code TEXT NOT NULL
            )
        ''')
        # Create files table with google_drive_id
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT,
                file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                google_drive_id TEXT,
                FOREIGN KEY (case_number) REFERENCES cases (case_number)
            )
        ''')
        self.conn.commit()

    def search_case(self):
        case_number = self.case_entry.get().strip()
        license_code = self.license_entry.get().strip()
        if not case_number or not license_code:
            messagebox.showerror("خطا", "لطفاً شماره پرونده و کد لایسنس را وارد کنید.")
            return

        cursor = self.conn.cursor()
        cursor.execute("SELECT license_code FROM cases WHERE case_number = ?", (case_number,))
        result = cursor.fetchone()

        self.file_listbox.delete(0, tk.END)
        if result:
            if result[0] == license_code:
                self.current_case = case_number
                cursor.execute("SELECT file_name FROM files WHERE case_number = ?", (case_number,))
                files = cursor.fetchall()
                for file in files:
                    self.file_listbox.insert(tk.END, file[0])
                messagebox.showinfo("موفقیت", f"پرونده {case_number} یافت شد.")
            else:
                messagebox.showerror("خطا", "کد لایسنس نادرست است.")
                self.current_case = None
        else:
            messagebox.showinfo("اطلاعات", f"پرونده‌ای با شماره {case_number} یافت نشد. می‌توانید پرونده جدید ایجاد کنید.")
            self.current_case = None

    def create_case(self):
        case_number = self.case_entry.get().strip()
        license_code = self.license_entry.get().strip()
        if not case_number or not license_code:
            messagebox.showerror("خطا", "لطفاً شماره پرونده و کد لایسنس را وارد کنید.")
            return

        cursor = self.conn.cursor()
        cursor.execute("SELECT case_number FROM cases WHERE case_number = ?", (case_number,))
        if cursor.fetchone():
            messagebox.showerror("خطا", f"پرونده با شماره {case_number} قبلاً وجود دارد.")
            return

        cursor.execute("INSERT INTO cases (case_number, license_code) VALUES (?, ?)", (case_number, license_code))
        self.conn.commit()
        self.current_case = case_number
        self.file_listbox.delete(0, tk.END)
        messagebox.showinfo("موفقیت", f"پرونده جدید با شماره {case_number} و کد لایسنس {license_code} ایجاد شد.")

    def add_file(self):
        if not self.current_case:
            messagebox.showerror("خطا", "ابتدا یک پرونده را جستجو کنید یا پرونده جدیدی ایجاد کنید.")
            return

        file_path = filedialog.askopenfilename()
        if file_path:
            file_name = os.path.basename(file_path)
            cursor = self.conn.cursor()
            cursor.execute("SELECT file_name FROM files WHERE case_number = ? AND file_name = ?", 
                          (self.current_case, file_name))
            if cursor.fetchone():
                messagebox.showerror("خطا", f"فایل {file_name} قبلاً در پرونده {self.current_case} وجود دارد.")
                return

            # Copy file to local directory
            case_dir = os.path.join(self.file_dir, self.current_case)
            if not os.path.exists(case_dir):
                os.makedirs(case_dir)
            local_path = os.path.join(case_dir, file_name)
            shutil.copyfile(file_path, local_path)

            # Upload to Google Drive
            file_metadata = {'name': file_name, 'parents': [self.drive_folder_id]}
            media = MediaFileUpload(file_path, resumable=True)
            uploaded_file = self.drive_service.files().create(body=file_metadata, media_body=media, fields='id').execute()
            drive_id = uploaded_file.get('id')

            cursor.execute("INSERT INTO files (case_number, file_name, file_path, google_drive_id) VALUES (?, ?, ?, ?)", 
                          (self.current_case, file_name, local_path, drive_id))
            self.conn.commit()
            self.file_listbox.insert(tk.END, file_name)
            messagebox.showinfo("موفقیت", f"فایل {file_name} به پرونده {self.current_case} اضافه شد.")

    def delete_file(self):
        if not self.current_case:
            messagebox.showerror("خطا", "ابتدا یک پرونده را جستجو کنید یا پرونده جدیدی ایجاد کنید.")
            return

        selected = self.file_listbox.curselection()
        if not selected:
            messagebox.showerror("خطا", "لطفاً یک فایل را انتخاب کنید.")
            return

        file_name = self.file_listbox.get(selected[0])
        if messagebox.askyesno("تأیید", f"آیا از حذف فایل {file_name} مطمئن هستید؟"):
            cursor = self.conn.cursor()
            cursor.execute("SELECT file_path, google_drive_id FROM files WHERE case_number = ? AND file_name = ?", 
                          (self.current_case, file_name))
            result = cursor.fetchone()
            if result:
                local_path, drive_id = result
                # Delete local file if exists
                if os.path.exists(local_path):
                    os.remove(local_path)
                # Delete from Google Drive if exists
                if drive_id:
                    try:
                        self.drive_service.files().delete(fileId=drive_id).execute()
                    except Exception as e:
                        messagebox.showerror("خطا", f"نمی‌توان فایل را از گوگل درایو حذف کرد: {str(e)}")
            cursor.execute("DELETE FROM files WHERE case_number = ? AND file_name = ?", 
                          (self.current_case, file_name))
            self.conn.commit()
            self.file_listbox.delete(selected[0])
            messagebox.showinfo("موفقیت", f"فایل {file_name} از پرونده {self.current_case} حذف شد.")

    def open_file(self, event):
        if not self.current_case:
            return

        selected = self.file_listbox.curselection()
        if selected:
            file_name = self.file_listbox.get(selected[0])
            cursor = self.conn.cursor()
            cursor.execute("SELECT file_path, google_drive_id FROM files WHERE case_number = ? AND file_name = ?", 
                          (self.current_case, file_name))
            result = cursor.fetchone()
            if result:
                local_path, drive_id = result
                if not os.path.exists(local_path) and drive_id:
                    # Download from Google Drive if local file doesn't exist
                    try:
                        request = self.drive_service.files().get_media(fileId=drive_id)
                        fh = io.BytesIO()
                        downloader = MediaIoBaseDownload(fh, request)
                        done = False
                        while not done:
                            status, done = downloader.next_chunk()
                        fh.seek(0)
                        with open(local_path, 'wb') as f:
                            f.write(fh.read())
                        # Update database with local path (already exists)
                    except Exception as e:
                        messagebox.showerror("خطا", f"نمی‌توان فایل را از گوگل درایو دانلود کرد: {str(e)}")
                        return

                try:
                    if platform.system() == "Windows":
                        os.startfile(local_path)
                    else:
                        webbrowser.open(f"file://{local_path}")
                except Exception as e:
                    messagebox.showerror("خطا", f"نمی‌توان فایل را باز کرد: {str(e)}")
            else:
                messagebox.showerror("خطا", f"مسیر فایل {file_name} یافت نشد.")

    def __del__(self):
        self.conn.close()

def main():
    root = tk.Tk()
    app = CaseManagementApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()