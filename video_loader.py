import cv2
import collections
import threading
import time
from PyQt5.QtCore import QObject

class VideoLoader(QObject):
    """
    Handles video capture and buffering with separate locks for responsiveness.
    """
    def __init__(self, buffer_size=64):
        super().__init__()
        self.buffer_size = buffer_size
        self.cap = None
        self.path = ""
        self.total_frames = 0
        self.fps = 30.0
        
        self.buffer_lock = threading.Lock()
        self.cap_lock = threading.Lock()
        
        self.buffer = {} 
        self.buffer_indices = collections.deque()
        
        self.running = True
        self.target_frame_index = -1 # The frame the UI last requested
        
        self.loader_thread = threading.Thread(target=self._loader_loop, daemon=True)
        self.loader_thread.start()

    def load_video(self, path):
        # Stop loader potentially or just reset
        with self.cap_lock:
            if self.cap:
                self.cap.release()
            self.cap = cv2.VideoCapture(path)
            if self.cap.isOpened():
                self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                self.fps = self.cap.get(cv2.CAP_PROP_FPS)
                if self.fps <= 0: self.fps = 25.0
                self.path = path
            else:
                self.total_frames = 0
                return False
        
        with self.buffer_lock:
            self.buffer.clear()
            self.buffer_indices.clear()
            self.target_frame_index = 0
            
        return True

    def _loader_loop(self):
        while self.running:
            if self.cap is None:
                time.sleep(0.1)
                continue
            
            # Determine target to load
            # Prioritize target_frame_index to target_frame_index + buffer_size
            target = self.target_frame_index
            if target < 0: 
                time.sleep(0.1)
                continue
                
            frame_to_load = -1
            
            with self.buffer_lock:
                # Find first missing frame in lookahead
                # We buffer slightly backwards too? No, just forward for now.
                for i in range(target, min(self.total_frames, target + self.buffer_size)):
                    if i not in self.buffer:
                        frame_to_load = i
                        break
            
            if frame_to_load != -1:
                # Load it
                frame = None
                with self.cap_lock:
                    if self.cap and self.cap.isOpened():
                        # Optimization: check if POS is close?
                        # For now, strict seek safe
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_to_load)
                        ret, f = self.cap.read()
                        if ret:
                            frame = f
                
                if frame is not None:
                    with self.buffer_lock:
                        if frame_to_load not in self.buffer: # Double check
                            self.buffer[frame_to_load] = frame
                            self.buffer_indices.append(frame_to_load)
                            
                            # Evict if too big
                            while len(self.buffer) > self.buffer_size:
                                idx = self.buffer_indices.popleft()
                                if idx in self.buffer:
                                    del self.buffer[idx]
                else:
                    # EOF or error, waiting
                    time.sleep(0.1)
            else:
                # Buffer full
                time.sleep(0.02)

    def get_frame(self, frame_index):
        """Returns frame and success flag. Non-blocking if in buffer."""
        self.target_frame_index = frame_index
        
        # Check buffer
        with self.buffer_lock:
            if frame_index in self.buffer:
                return self.buffer[frame_index], True
        
        # Immediate load (blocking / slow path)
        # This happens likely on big jumps or seek
        frame = None
        with self.cap_lock:
            if self.cap and self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                ret, f = self.cap.read()
                if ret:
                    frame = f
        
        if frame is not None:
            # Optionally add to buffer?
            with self.buffer_lock:
                self.buffer[frame_index] = frame
                self.buffer_indices.append(frame_index)
            return frame, True
            
        return None, False
        
    def close(self):
        self.running = False
        # Do not join loader thread in main thread if it blocks UI?
        # But for clean exit, we should.
        pass
