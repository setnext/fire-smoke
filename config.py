"""
Configuration file for Fire & Smoke Detection System
"""

# Model Configuration
MODEL_CONFIG = {
    "model_path": r"C:\Users\vijay\Downloads\best (6).pt",  # Path to your YOLO model
    "confidence_threshold": 0.25,
    "image_size": 640
}

# Video Configuration
VIDEO_CONFIG = {
    "video_path": r"C:\Users\vijay\Downloads\fire.mp4",  # Local video file
    "display_video": True,      # Show detection window
    "save_video": False,        # Save output video (optional)
    "output_video_path": "output/output_fire_detection.avi"
}


# Logging Configuration
LOGGING_CONFIG = {
    "log_file": "output/logs/fire_smoke.log",
    "log_level": "INFO"
}
