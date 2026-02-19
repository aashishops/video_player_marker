import json
import os

class CheckpointManager:
    def __init__(self, checkpoint_file="checkpoint.json"):
        self.checkpoint_file = checkpoint_file

    def save_checkpoint(self, video_path, frame_index, annotations):
        """
        Saves the current state to a JSON file.
        :param video_path: Absolute path to the current video file.
        :param frame_index: Current frame index (int).
        :param annotations: List of annotations (dicts or tuples) for the current video.
        """
        data = {
            "last_video_path": video_path,
            "last_frame_index": frame_index,
            "annotations": annotations  # This could be all annotations or just current video's
        }
        try:
            with open(self.checkpoint_file, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Error saving checkpoint: {e}")

    def load_checkpoint(self):
        """
        Loads the state from the JSON file.
        :return: dict or None if file doesn't exist or error.
        """
        if not os.path.exists(self.checkpoint_file):
            return None
        
        try:
            with open(self.checkpoint_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading checkpoint: {e}")
            return None
