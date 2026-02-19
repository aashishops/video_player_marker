import sys
import os
import cv2
import numpy as np
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QTableWidget, QTableWidgetItem, QFileDialog, 
                             QHeaderView, QMessageBox, QAbstractItemView, QSlider, QShortcut)
from PyQt5.QtCore import Qt, pyqtSlot, QThread, pyqtSignal, QTimer, QObject, QEvent
from PyQt5.QtGui import QImage, QPixmap, QKeySequence

# Import our modules
from video_loader import VideoLoader
from annotation_manager import AnnotationManager
from checkpoint_manager import CheckpointManager

class VideoDisplayThread(QThread):
    def __init__(self, video_loader):
        super().__init__()
        self.video_loader = video_loader
        self._run_flag = True
        self.playing = False
        self.current_frame_index = 0
    
    change_pixmap_signal = pyqtSignal(np.ndarray)
        
    def run(self):
        while self._run_flag:
            if self.playing:
                next_frame = self.current_frame_index
                frame, success = self.video_loader.get_frame(next_frame)
                if success:
                    self.change_pixmap_signal.emit(frame)
                    # Use a rough fps logic from loader or 30
                    sleep_ms = int(1000.0 / self.video_loader.fps) if self.video_loader.fps > 0 else 30
                    self.current_frame_index += 1
                    self.msleep(sleep_ms)
                else:
                    if next_frame >= self.video_loader.total_frames and self.video_loader.total_frames > 0:
                        self.playing = False
                    else:
                        self.msleep(10)
            else:
                self.msleep(10)

    def play(self, start_frame):
        self.current_frame_index = start_frame
        self.playing = True

    def pause(self):
        self.playing = False

    def stop(self):
        self._run_flag = False
        self.wait()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gait Annotation Tool (Keyboard ONLY)")
        self.resize(1200, 800)

        # Managers
        self.annotation_manager = AnnotationManager()
        self.checkpoint_manager = CheckpointManager()
        self.video_loader = VideoLoader()
        
        # State
        self.video_files = []
        self.current_video_index = -1
        self.current_frame = 0
        self.total_frames = 0
        self.video_path = ""
        self.annotations_loaded = False 

        # UI Components
        self.setup_ui()
        
        # Setup POWERFUL Shortcuts (that ignore focus mostly)
        self.setup_shortcuts()
        
        # Display Thread
        self.display_thread = VideoDisplayThread(self.video_loader)
        self.display_thread.change_pixmap_signal.connect(self.update_image)
        self.display_thread.start()
        
        # Checkpoint
        QTimer.singleShot(100, self.check_resume_session)
        QTimer.singleShot(500, self.open_folder_init) # Force prompt at start if desired?

    def setup_shortcuts(self):
        # We use QShortcut with context=Qt.ApplicationShortcut to ensure they work globally
        # UNLESS the focused widget consumes them. QTableWidget editing consumes keys.
        # But navigation keys should work if not editing.
        
        # Space: Play/Pause
        self.sc_play = QShortcut(QKeySequence(Qt.Key_Space), self)
        self.sc_play.activated.connect(self.toggle_play)
        
        # Left/Right: Frame Step
        self.sc_left = QShortcut(QKeySequence(Qt.Key_Left), self)
        self.sc_left.activated.connect(self.prev_frame)
        self.sc_right = QShortcut(QKeySequence(Qt.Key_Right), self)
        self.sc_right.activated.connect(self.next_frame)
        
        # Z/X: Video Navigation
        self.sc_prev_vid = QShortcut(QKeySequence(Qt.Key_Z), self)
        self.sc_prev_vid.activated.connect(self.prev_video)
        self.sc_next_vid = QShortcut(QKeySequence(Qt.Key_X), self)
        self.sc_next_vid.activated.connect(self.next_video)
        
        # N: New Row
        self.sc_new = QShortcut(QKeySequence(Qt.Key_N), self)
        self.sc_new.activated.connect(self.add_manual_row)
        
        # Enter: Save
        self.sc_save = QShortcut(QKeySequence(Qt.Key_Return), self)
        self.sc_save.activated.connect(self.save_annotations)
        self.sc_save2 = QShortcut(QKeySequence(Qt.Key_Enter), self)
        self.sc_save2.activated.connect(self.save_annotations)
        
        # Del: Delete Row
        self.sc_del = QShortcut(QKeySequence(Qt.Key_Delete), self)
        self.sc_del.activated.connect(self.delete_selected_row)
        
        # O: Open Folder (Since we removed buttons)
        self.sc_open = QShortcut(QKeySequence(Qt.Key_O), self)
        self.sc_open.activated.connect(self.open_folder)

    def setup_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # Video Display
        self.image_label = QLabel(self)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("background-color: black;")
        self.image_label.setMinimumSize(640, 480)
        self.main_layout.addWidget(self.image_label, stretch=3)

        # Info
        self.info_layout = QHBoxLayout()
        self.file_label = QLabel("Press 'O' to Open Folder")
        self.file_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.frame_label = QLabel("Frame: 0 / 0")
        self.fps_label = QLabel("FPS: 0")
        self.info_layout.addWidget(self.file_label)
        self.info_layout.addStretch()
        self.info_layout.addWidget(self.frame_label)
        self.info_layout.addWidget(self.fps_label)
        self.main_layout.addLayout(self.info_layout)

        # Slider (NoFocus)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setFocusPolicy(Qt.NoFocus)
        self.slider.sliderMoved.connect(self.set_position)
        self.slider.sliderPressed.connect(self.slider_pressed)
        self.slider.sliderReleased.connect(self.slider_released)
        self.main_layout.addWidget(self.slider)

        # NO BUTTONS HERE as requested.
        
        # Annotation Table
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["Start Frame", "End Frame"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.AnyKeyPressed)
        # We need to make sure table doesn't steal focus unnecessarily, 
        # BUT user needs to type in it.
        # Shortcuts context ApplicationShortcut should override table unless it is editing?
        self.main_layout.addWidget(self.table, stretch=1)
        
        instructions = (
            "KEYBOARD CONTROLS (NO BUTTONS):\n"
            "O: Open Folder\n"
            "SPACE: Play/Pause  |  LEFT/RIGHT: Frame Step\n"
            "N: Add New Row\n"
            "ENTER: Save to CSV  |  DEL: Delete Row\n"
            "Z: Prev Video  |  X: Next Video"
        )
        self.lbl_instructions = QLabel(instructions)
        self.lbl_instructions.setAlignment(Qt.AlignCenter)
        self.lbl_instructions.setStyleSheet("color: #444; font-size: 12px;")
        self.main_layout.addWidget(self.lbl_instructions)

    # Logic Implementation...
    def open_folder_init(self):
        # Optional: Auto prompt? No, wait for user.
        pass

    def open_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Video Folder")
        if folder:
            self.load_videos_from_folder(folder)
            if self.video_files:
                self.load_video_by_index(0)

    def delete_selected_row(self):
        # Only works if not editing a cell?
        if self.table.state() == QAbstractItemView.EditingState:
             return
        
        rows = self.table.selectionModel().selectedRows()
        if not rows:
             indexes = self.table.selectionModel().selectedIndexes()
             if indexes:
                rows_idx = set(i.row() for i in indexes)
                for r in sorted(rows_idx, reverse=True):
                    self.table.removeRow(r)
                self.sync_annotations_to_manager()
             return

        for index in sorted([r.row() for r in rows], reverse=True):
             self.table.removeRow(index)
        self.sync_annotations_to_manager()

    def add_manual_row(self):
        if self.table.state() == QAbstractItemView.EditingState:
             return # Don't add row while typing numbers?
             
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        # Pre-fill
        s_item = QTableWidgetItem(str(self.current_frame))
        s_item.setTextAlignment(Qt.AlignCenter)
        self.table.setItem(row, 0, s_item)
        
        e_item = QTableWidgetItem(str(self.current_frame))
        e_item.setTextAlignment(Qt.AlignCenter)
        self.table.setItem(row, 1, e_item)
        
        self.table.scrollToBottom()
        # self.table.editItem(s_item) # Could enable auto edit
        self.sync_annotations_to_manager()

    def save_annotations(self):
        # Force commit
        if self.table.state() == QAbstractItemView.EditingState:
             self.table.setCurrentItem(None) 
             
        self.sync_annotations_to_manager()
        self.annotation_manager.save_to_csv()
        QMessageBox.information(self, "Saved", "Annotations saved to CSV.")

    def sync_annotations_to_manager(self):
        csv_name = os.path.basename(self.video_path)
        self.annotation_manager.clear_annotations_for_video(csv_name)
        for row in range(self.table.rowCount()):
            try:
                start_item = self.table.item(row, 0)
                end_item = self.table.item(row, 1)
                start = int(start_item.text()) if start_item else 0
                end = int(end_item.text()) if end_item else 0
                self.annotation_manager.add_annotation(csv_name, start, end)
            except ValueError:
                pass
        self.save_checkpoint()

    def save_checkpoint(self):
        self.checkpoint_manager.save_checkpoint(self.video_path, self.current_frame, self.annotation_manager.annotations)

    def check_resume_session(self):
        data = self.checkpoint_manager.load_checkpoint()
        if data and os.path.exists(data.get("last_video_path", "")):
            reply = QMessageBox.question(self, 'Resume Session', 
                                         "Resume from last session?", 
                                         QMessageBox.Yes | QMessageBox.No, 
                                         QMessageBox.Yes)
            if reply == QMessageBox.Yes:
                self.resume_session(data)
            else:
                pass 

    def load_videos_from_folder(self, folder):
        supported_ext = ('.mp4', '.avi', '.mov', '.mkv')
        self.video_files = sorted(
            [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(supported_ext)]
        )
        if not self.video_files:
            QMessageBox.warning(self, "No Videos", "No supported videos found.")
        
    def load_video_by_index(self, index):
        if 0 <= index < len(self.video_files):
            self.display_thread.pause()
            self.current_video_index = index
            path = self.video_files[index]
            self.video_path = path

            if self.video_loader.load_video(path):
                self.total_frames = self.video_loader.total_frames
                self.slider.setRange(0, self.total_frames - 1)
                self.fps_label.setText(f"FPS: {self.video_loader.fps:.2f}")
                
                self.current_frame = 0
                self.display_thread.current_frame_index = 0
                self.file_label.setText(f"File: {os.path.basename(path)} ({index+1}/{len(self.video_files)})")
                self.update_frame_display()
                
                self.load_annotations_for_current_video()
                self.save_checkpoint()

    def load_annotations_for_current_video(self):
        self.table.blockSignals(True)
        if not self.annotations_loaded:
             self.annotation_manager.load_from_csv()
             self.annotations_loaded = True
        
        csv_name = os.path.basename(self.video_path)
        anns = self.annotation_manager.get_annotations_for_video(csv_name)
        
        self.table.setRowCount(0)
        for ann in anns:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(ann['start_frame'])))
            self.table.setItem(row, 1, QTableWidgetItem(str(ann['end_frame'])))

        self.table.blockSignals(False)

    def resume_session(self, data):
        last_path = data.get("last_video_path")
        last_frame = data.get("last_frame_index", 0)
        annotations = data.get("annotations", [])
        
        self.annotation_manager.annotations = annotations
        self.annotations_loaded = True
        
        folder = os.path.dirname(last_path)
        if os.path.exists(folder):
            self.load_videos_from_folder(folder)
            try:
                idx = self.video_files.index(last_path)
                self.load_video_by_index(idx)
                
                self.current_frame = last_frame
                self.display_thread.current_frame_index = last_frame
                self.update_frame_display()
                self.slider.setValue(last_frame)
            except ValueError:
                pass

    def toggle_play(self):
        if self.display_thread.playing:
            self.display_thread.pause()
        else:
            self.display_thread.play(self.current_frame)

    def stop_video(self):
        self.display_thread.pause()
        self.current_frame = 0
        self.display_thread.current_frame_index = 0
        self.update_frame_display()

    def next_video(self):
        if self.current_video_index < len(self.video_files) - 1:
            self.load_video_by_index(self.current_video_index + 1)

    def prev_video(self):
        if self.current_video_index > 0:
            self.load_video_by_index(self.current_video_index - 1)

    def next_frame(self):
        self.display_thread.pause()
        if self.current_frame < self.total_frames - 1:
            self.current_frame += 1
            self.display_thread.current_frame_index = self.current_frame
            self.update_frame_display()

    def prev_frame(self):
        self.display_thread.pause()
        if self.current_frame > 0:
            self.current_frame -= 1
            self.display_thread.current_frame_index = self.current_frame
            self.update_frame_display()

    def set_position(self, position):
        self.display_thread.pause()
        self.current_frame = position
        self.display_thread.current_frame_index = position
        self.update_frame_display()

    def slider_pressed(self):
        self.display_thread.pause()

    def slider_released(self):
        pass

    def update_frame_display(self):
         frame, ret = self.video_loader.get_frame(self.current_frame)
         if ret:
             self.update_image(frame)

    @pyqtSlot(np.ndarray)
    def update_image(self, cv_img):
        if self.sender() == self.display_thread and self.display_thread.playing:
             self.current_frame = self.display_thread.current_frame_index - 1
        
        self.frame_label.setText(f"Frame: {self.current_frame} / {self.total_frames}")
        self.slider.blockSignals(True)
        self.slider.setValue(self.current_frame)
        self.slider.blockSignals(False)

        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio)
        self.image_label.setPixmap(QPixmap.fromImage(p))

    def closeEvent(self, event):
        self.save_checkpoint()
        self.display_thread.stop()
        self.video_loader.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
