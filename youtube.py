from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QRadioButton, QProgressBar, QLabel, QFileDialog, QMessageBox, QComboBox)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from yt_dlp import YoutubeDL
import os
import threading
import sys
import subprocess
import socket

class DownloadSignals(QObject):
    progress_signal = pyqtSignal(dict)
    status_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()
    error_signal = pyqtSignal(str, str) 
    success_signal = pyqtSignal(str, str) 

class YouTubeDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Downloader")
        self.setFixedSize(600, 500)
        self.download_thread = None
        self.cancel_download = False
        self.signals = DownloadSignals()

        # Connecter les signaux
        self.signals.progress_signal.connect(self.update_progress)
        self.signals.status_signal.connect(self.update_status)
        self.signals.finished_signal.connect(self.download_finished)
        self.signals.error_signal.connect(self.show_error)
        self.signals.success_signal.connect(self.show_success)

        # Main widget and layout
        widget = QWidget()
        self.setCentralWidget(widget)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # URL input
        self.url_input = QLineEdit(placeholderText="Enter YouTube URL")
        layout.addWidget(QLabel("YouTube URL:"))
        layout.addWidget(self.url_input)

        # Output folder
        folder_layout = QHBoxLayout()
        base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        default_output = os.path.join(base_path, "downloads")
        self.folder_input = QLineEdit(default_output)
        folder_btn = QPushButton("Browse")
        folder_btn.clicked.connect(self.browse_folder)
        folder_layout.addWidget(self.folder_input)
        folder_layout.addWidget(folder_btn)
        layout.addWidget(QLabel("Output Folder:"))
        layout.addLayout(folder_layout)

        # Download type
        self.is_video = True
        type_layout = QHBoxLayout()
        self.video_btn = QRadioButton("Video (MP4)", checked=True)
        self.video_btn.toggled.connect(self.on_type_changed)
        self.audio_btn = QRadioButton("Audio (MP3)")
        self.audio_btn.toggled.connect(self.on_type_changed)
        type_layout.addWidget(self.video_btn)
        type_layout.addWidget(self.audio_btn)
        layout.addWidget(QLabel("Download Type:"))
        layout.addLayout(type_layout)

        # Quality selection
        quality_layout = QHBoxLayout()
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["Best", "720p", "480p", "360p"])
        quality_layout.addWidget(QLabel("Quality:"))
        quality_layout.addWidget(self.quality_combo)
        quality_layout.addStretch()
        layout.addLayout(quality_layout)

        # Progress and status
        self.progress = QProgressBar()
        self.status = QLabel("Ready")
        layout.addWidget(QLabel("Progress:"))
        layout.addWidget(self.progress)
        layout.addWidget(self.status)

        # Buttons
        btn_layout = QHBoxLayout()
        self.download_btn = QPushButton("Download")
        self.download_btn.clicked.connect(self.start_download)
        self.cancel_btn = QPushButton("Cancel", enabled=False)
        self.cancel_btn.clicked.connect(self.cancel)
        btn_layout.addWidget(self.download_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        # Styling
        self.setStyleSheet("""
            QMainWindow { 
                background: #2b2b2b; 
            }
            QLabel { 
                color: #ffffff; 
                font-size: 14px; 
                font-weight: bold;
            }
            QLineEdit { 
                background: #3c3f41; 
                color: #ffffff; 
                border: 1px solid #555; 
                padding: 8px; 
                border-radius: 5px; 
                font-size: 14px;
            }
            QPushButton { 
                background: #1e90ff; 
                color: #ffffff; 
                padding: 10px; 
                border-radius: 5px; 
                font-size: 14px; 
                font-weight: bold;
                border: none;
            }
            QPushButton:hover { 
                background: #4682b4; 
            }
            QPushButton:disabled { 
                background: #555; 
                color: #888;
            }
            QRadioButton { 
                color: #ffffff; 
                font-size: 14px;
                padding: 5px;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
            }
            QRadioButton::indicator:checked {
                background: #1e90ff;
                border: 2px solid #ffffff;
                border-radius: 8px;
            }
            QProgressBar { 
                background: #3c3f41; 
                color: #ffffff; 
                border-radius: 5px; 
                text-align: center; 
                height: 20px;
                font-size: 12px;
            }
            QProgressBar::chunk { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1e90ff, stop:1 #00ff00);
                border-radius: 5px;
            }
            QComboBox {
                background: #3c3f41;
                color: #ffffff;
                border: 1px solid #555;
                padding: 5px;
                border-radius: 5px;
                min-width: 100px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background: #3c3f41;
                color: #ffffff;
                selection-background-color: #1e90ff;
            }
        """)

        # Créer le dossier downloads s'il n'existe pas
        os.makedirs(default_output, exist_ok=True)

    def on_type_changed(self):
        self.is_video = self.video_btn.isChecked()

    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder", os.getcwd())
        if folder:
            self.folder_input.setText(folder)

    def update_progress(self, d):
        status = d.get('status', 'unknown')
        
        if status == 'downloading':
            # Multiple méthodes pour obtenir le pourcentage
            percent = 0
            
            # Méthode 1: _percent_str
            if '_percent_str' in d:
                try:
                    percent_str = d['_percent_str'].replace('%', '').strip()
                    percent = float(percent_str)
                except (ValueError, TypeError):
                    pass
            
            # Méthode 2: Calcul manuel si total et downloaded sont disponibles
            elif 'total_bytes' in d and 'downloaded_bytes' in d:
                try:
                    total = d['total_bytes']
                    downloaded = d['downloaded_bytes']
                    if total > 0:
                        percent = (downloaded / total) * 100
                except (ValueError, TypeError, ZeroDivisionError):
                    pass
            
            # Méthode 3: _total_bytes_estimate et downloaded_bytes
            elif '_total_bytes_estimate' in d and 'downloaded_bytes' in d:
                try:
                    total = d['_total_bytes_estimate']
                    downloaded = d['downloaded_bytes']
                    if total > 0:
                        percent = (downloaded / total) * 100
                except (ValueError, TypeError, ZeroDivisionError):
                    pass
            
            # S'assurer que le pourcentage est entre 0 et 100
            percent = max(0, min(100, percent))
            self.progress.setValue(int(percent))
            
            speed = d.get('_speed_str', 'N/A')
            eta = d.get('_eta_str', 'N/A')
            self.status.setText(f"Downloading... {int(percent)}% | Speed: {speed} | ETA: {eta}")
        
        elif status == 'preparing':
            self.status.setText("Preparing download...")
            self.progress.setValue(0)
        
        elif status == 'processing':
            self.status.setText("Processing file...")
            self.progress.setValue(90)  
        
        elif status == 'finished':
            self.progress.setValue(100)
            self.status.setText("Finalizing download...")

    def update_status(self, message):
        self.status.setText(message)

    def show_error(self, title, message):
        QMessageBox.critical(self, title, message)

    def show_success(self, title, message):
        QMessageBox.information(self, title, message)

    def download_finished(self):
        self.download_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setValue(0)
        self.download_thread = None 

    def check_ffmpeg(self):
        """Vérifie si ffmpeg est disponible, y compris dans le dossier de l'exécutable"""
        try:
            result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True)
            if result.returncode == 0:
                return True
        except:
            pass
        try:
            ffmpeg_path = os.path.join(os.path.dirname(sys.executable), "ffmpeg.exe")
            result = subprocess.run([ffmpeg_path, '-version'], capture_output=True, text=True)
            return result.returncode == 0
        except:
            return False

    def is_online(self):
        """Vérifie la connectivité internet"""
        try:
            socket.create_connection(("www.google.com", 80), timeout=2)
            return True
        except OSError:
            return False

    def download(self):
        if not self.is_online():
            self.signals.status_signal.emit("Error: No internet connection")
            self.signals.error_signal.emit("Error", "No internet connection. Please check your network.")
            self.signals.finished_signal.emit()
            return

        url = self.url_input.text().strip()
        output_path = self.folder_input.text().strip()

        if not url:
            self.signals.status_signal.emit("Error: Enter a YouTube URL")
            self.signals.error_signal.emit("Error", "Please enter a valid YouTube URL")
            self.signals.finished_signal.emit()
            return

        if not os.path.exists(output_path):
            try:
                os.makedirs(output_path, exist_ok=True)
            except Exception as e:
                self.signals.status_signal.emit(f"Error: Cannot create output folder - {str(e)}")
                self.signals.error_signal.emit("Error", f"Cannot create output folder: {str(e)}")
                self.signals.finished_signal.emit()
                return

        self.signals.status_signal.emit("Initializing...")
        self.progress.setValue(0)

        try:
            ydl_opts = {
                'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
                'progress_hooks': [self.progress_hook],
                'noplaylist': True,
                'nocheckcertificate': True,
            }

            ffmpeg_available = self.check_ffmpeg()

            if not self.is_video:
                if ffmpeg_available:
                    ydl_opts.update({
                        'format': 'bestaudio/best',
                        'postprocessors': [{
                            'key': 'FFmpegExtractAudio',
                            'preferredcodec': 'mp3',
                            'preferredquality': '192',
                        }],
                    })
                    self.signals.status_signal.emit("FFmpeg detected - Converting to MP3")
                else:
                    ydl_opts.update({
                        'format': 'bestaudio[ext=m4a]/bestaudio/best',
                    })
                    self.signals.status_signal.emit("Downloading native audio (m4a)")
            else:
                quality = self.quality_combo.currentText()
                if ffmpeg_available:
                    if quality == "Best":
                        ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
                    elif quality == "720p":
                        ydl_opts['format'] = 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best'
                    elif quality == "480p":
                        ydl_opts['format'] = 'bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best'
                    else:  # 360p
                        ydl_opts['format'] = 'bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[height<=360][ext=mp4]/best'
                    self.signals.status_signal.emit("FFmpeg detected - Optimal quality")
                else:
                    if quality == "Best":
                        ydl_opts['format'] = 'best[ext=mp4]/best'
                    elif quality == "720p":
                        ydl_opts['format'] = 'best[height<=720][ext=mp4]/best'
                    elif quality == "480p":
                        ydl_opts['format'] = 'best[height<=480][ext=mp4]/best'
                    else:  # 360p
                        ydl_opts['format'] = 'best[height<=360][ext=mp4]/best'
                    self.signals.status_signal.emit("Pre-merged format (no FFmpeg)")

            with YoutubeDL(ydl_opts) as ydl:
                try:
                    info = ydl.extract_info(url, download=False)
                    title = info.get('title', 'Unknown')
                    self.signals.status_signal.emit(f"Downloading: {title}")
                except Exception as e:
                    self.signals.status_signal.emit(f"Error: Invalid URL - {str(e)}")
                    self.signals.error_signal.emit("Error", f"Invalid URL: {str(e)}")
                    self.signals.finished_signal.emit()
                    return

                ydl.download([url])

                if not self.cancel_download:
                    self.signals.status_signal.emit("Download completed!")
                    if not ffmpeg_available and not self.is_video:
                        self.signals.status_signal.emit("Download completed! (m4a file)")
                    self.signals.success_signal.emit("Success", "Download completed successfully!")
                else:
                    self.signals.status_signal.emit("Download cancelled")
        except Exception as e:
            error_msg = f"Error: {str(e)}"
            self.signals.status_signal.emit(error_msg)
            self.signals.error_signal.emit("Error", error_msg)
        finally:
            self.signals.finished_signal.emit()

    def progress_hook(self, d):
        if self.cancel_download:
            raise Exception("Download cancelled by user")
        
        if d and isinstance(d, dict):
            self.signals.progress_signal.emit(d)

    def start_download(self):
        if self.download_thread and self.download_thread.is_alive():
            self.signals.status_signal.emit("Download already in progress.")
            self.signals.error_signal.emit("Warning", "A download is already in progress.")
            return

        self.download_thread = threading.Thread(target=self.download)
        self.download_thread.daemon = True
        self.download_thread.start()

        self.download_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.cancel_download = False

    def cancel(self):
        self.cancel_download = True
        self.signals.status_signal.emit("Cancelling...")
        self.download_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = YouTubeDownloader()
    if window.check_ffmpeg():
        print("FFmpeg est installé")
    else:
        print("FFmpeg n'est pas installé")
    window.show()
    sys.exit(app.exec())