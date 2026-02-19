import csv
import os

class AnnotationManager:
    def __init__(self, csv_file="output_annotations.csv"):
        self.csv_file = csv_file
        self.annotations = []  # List of dictionaries: {'file_name': str, 'start': int, 'end': int}

    def add_annotation(self, file_name, start_frame, end_frame):
        """Adds a new annotation record."""
        self.annotations.append({
            'file_name': file_name,
            'start_frame': start_frame,
            'end_frame': end_frame
        })

    def remove_annotation(self, index):
        """Removes an annotation by index."""
        if 0 <= index < len(self.annotations):
            del self.annotations[index]

    def get_annotations_for_video(self, file_name):
        """Returns list of annotations for a specific video filename."""
        return [ann for ann in self.annotations if ann['file_name'] == file_name]

    def clear_annotations_for_video(self, file_name):
        """Removes all annotations for a specific video (used when reloading or clearing)."""
        self.annotations = [ann for ann in self.annotations if ann['file_name'] != file_name]

    def save_to_csv(self):
        """Appends ALL current annotations to the CSV file. 
        Note: This simplistic approach might duplicate if not handled carefully.
        Better approach for this specific request:
        "Append to CSV file... If multiple rows exist for same video: write multiple lines."
        
        The user wants to 'save annotations to CSV' when pressing SUBMIT for a video.
        So we should probably append only the NEW annotations for that video?
        Or rewrite the whole file? 
        Rewriting is safer to avoid duplicates if we edit.
        User requirements: "Append to CSV file... If multiple rows exist for same video: write multiple lines."
        This implies we might just append. But if we edit, appending creates duplicates.
        Given "Checkpoint System... reload previous annotations", we likely read everything into memory on start.
        So writing everything back to CSV (overwriting) is the cleanest way to ensure consistency 
        and support deletions/edits without complex diffing.
        """
        fieldnames = ['file_name', 'start_frame', 'end_frame']
        
        # We will overwrite the file to ensure current state is exactly reflected (handles deletions/edits).
        # Use 'w' mode.
        try:
            with open(self.csv_file, 'w', newline='') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                # writer.writeheader() # User didn't ask for header, but purely data? 
                # Example: walk_01.mp4,120,340.  No header shown in example.
                # I will Skip header to match example strictly.
                
                for ann in self.annotations:
                    writer.writerow(ann)
            print(f"Saved {len(self.annotations)} annotations to {self.csv_file}")
        except Exception as e:
            print(f"Error saving CSV: {e}")

    def load_from_csv(self):
        """Loads annotations from existing CSV to restore state."""
        if not os.path.exists(self.csv_file):
            return

        self.annotations = []
        try:
            with open(self.csv_file, 'r', newline='') as csvfile:
                reader = csv.reader(csvfile)
                for row in reader:
                    if len(row) >= 3:
                        # Assuming format: filename, start, end
                        try:
                            file_name = row[0]
                            start = int(row[1])
                            end = int(row[2])
                            self.annotations.append({
                                'file_name': file_name,
                                'start_frame': start,
                                'end_frame': end
                            })
                        except ValueError:
                            continue # Skip malformed lines
        except Exception as e:
            print(f"Error loading CSV: {e}")
