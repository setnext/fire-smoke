# import time
# import threading
# from threading import Thread
# import cv2
# import uuid
# import os
# import boto3
# import mysql.connector
# from ultralytics import YOLO
# from dotenv import load_dotenv

# load_dotenv()


# class Engine:
#     def __init__(self, model_path: str, video_path: str):
#         self.model_path = model_path
#         self.video_path = video_path

#         self.model = None
#         self.latest_frame = None

#         self._running = False
#         self._lock = threading.Lock()
#         self._frame_event = threading.Event()

#         # In-memory history (UI still uses this)
#         # self.history = []

#         # Detection state
#         self.last_seen = {"fire": 0, "smoke": 0}
#         self.active_episode = {"fire": None, "smoke": None}
#         self.frame_hits = {"fire": 0, "smoke": 0}
#         self.alarm_triggered = {"fire": False, "smoke": False}

#         self.detection_stats = {
#             "fire": {"detected": False, "percentage": 0, "alarm": False},
#             "smoke": {"detected": False, "percentage": 0, "alarm": False},
#         }

#     # --------------------------------------------------
#     def load_model(self):
#         print("📦 Loading YOLO model...")
#         self.model = YOLO(self.model_path)
#         print("✅ Model loaded")

#     # --------------------------------------------------
#     def is_running(self):
#         with self._lock:
#             return self._running

#     # --------------------------------------------------
#     def start(self):
#         with self._lock:
#             if self._running:
#                 return
#             self._running = True

#         Thread(target=self.run_inference, daemon=True).start()

#     # --------------------------------------------------
#     def stop(self):
#         with self._lock:
#             self._running = False

#     # --------------------------------------------------
#     def _save_episode(self, label, start, end, alarm):
#         self.history.append({
#             "date": time.strftime("%Y-%m-%d"),
#             "from": time.strftime("%H:%M:%S", time.localtime(start)),
#             "to": time.strftime("%H:%M:%S", time.localtime(end)),
#             "duration": int(end - start),
#             "detected_class": label,
#             "action": "alarm" if alarm else "cleared",
#         })

#     # --------------------------------------------------
#     def _update_detection(self, results):
#         now = time.time()
#         detected = []

#         # 1️⃣ Collect detections (confidence filtered)
#         if results.boxes is not None:
#             for box in results.boxes:
#                 conf = float(box.conf)
#                 name = self.model.names[int(box.cls)].lower()

#                 if conf < 0.3:
#                     continue

#                 if "fire" in name:
#                     detected.append("fire")
#                 elif "smoke" in name:
#                     detected.append("smoke")

#         # 2️⃣ Per-label state machine
#         for label in ["fire", "smoke"]:
#             stat = self.detection_stats[label]

#             # Frame debounce (5 frames)
#             if label in detected:
#                 self.frame_hits[label] += 1
#             else:
#                 self.frame_hits[label] = 0

#             # Only mark detected after 5 frames
#             if self.frame_hits[label] >= 5:
#                 self.last_seen[label] = now
#                 stat["detected"] = True

#                 if self.active_episode[label] is None:
#                     self.active_episode[label] = now

#                 duration = now - self.active_episode[label]
#                 stat["percentage"] = min(int(duration * 10), 100)

#                 # Alarm after 10 seconds
#                 if duration >= 10:
#                     stat["alarm"] = True

#                     # Trigger only once per episode
#                     if not self.alarm_triggered[label]:
#                         self.alarm_triggered[label] = True
#                         print(f"🚨 ALARM CONFIRMED for {label.upper()} — triggering DB insert")

#                         Thread(
#                          target=self._capture_and_store,
#                         args=(label,),
#                         daemon=True
#                         ).start()

#             # Reset when detection disappears
#             else:
#                if stat["detected"] and now - self.last_seen[label] > 1:

#         # ✅ SAVE ONLY IF ALARM WAS TRIGGERED
#                 if stat["alarm"] and self.active_episode[label]:
#                   self._save_episode(
#                 label,
#                 self.active_episode[label],
#                 now,
#                 alarm=True,
#             )

#         # Reset state
#         self.active_episode[label] = None
#         self.alarm_triggered[label] = False
#         self.frame_hits[label] = 0

#         stat.update({
#             "detected": False,
#             "percentage": 0,
#             "alarm": False,
#         })

#     # --------------------------------------------------
#     def _capture_and_store(self, label, confidence=0.6):
#         print(f"📸 ENTERED _capture_and_store for {label.upper()}")
#         if self.latest_frame is None:
            
#             return

#         # -------------------------
#         # Save screenshot locally
#         # -------------------------
#         filename = f"{label}_{uuid.uuid4()}.jpg"
#         temp_dir = os.getenv("TEMP", ".")
#         local_path = os.path.join(temp_dir, filename)

#         cv2.imwrite(local_path, self.latest_frame)

#         # -------------------------
#         # Upload to S3
#         # -------------------------
#         s3 = boto3.client(
#             "s3",
#             aws_access_key_id=os.getenv("AWS_KEY"),
#             aws_secret_access_key=os.getenv("AWS_SECRET"),
#             region_name=os.getenv("AWS_REGION"),
#         )

#         bucket = os.getenv("AWS_BUCKET_NAME")
#         s3.upload_file(
#             local_path,
#             bucket,
#             filename,
#             ExtraArgs={"ACL": "public-read"},
#         )

#         image_url = f"https://{bucket}.s3.{os.getenv('AWS_REGION')}.amazonaws.com/{filename}"

#         # -------------------------
#         # Insert into MySQL (MATCHES YOUR TABLE)
#         # -------------------------
#         print("📝 Inserting Fire/Smoke row into DB...")

#         conn = mysql.connector.connect(
#             host=os.getenv("DB_HOST"),
#             user=os.getenv("DB_USER"),
#             password=os.getenv("DB_PASSWORD"),
#             database=os.getenv("DB_NAME"),
#         )

#         cursor = conn.cursor()

#         now = time.strftime("%Y-%m-%d %H:%M:%S")

#         cursor.execute(
#             f"""
#             INSERT INTO {os.getenv('DB_TABLE')}
#             (
#                 date,
#                 `from`,
#                 `to`,
#                 project_id,
#                 project_name,
#                 anamoly_type,
#                 image_url
#             )
#             VALUES
#             (
#                 CURDATE(),
#                 %s,
#                 %s,
#                 %s,
#                 %s,
#                 %s,
#                 %s
#             )
#             """,
#             (
#                 now,
#                 now,
#                 "fire-smoke-detection",
#                 "Fire Smoke Detection",
#                 label.upper(),
#                 image_url,
#             ),
#         )

#         conn.commit()
#         cursor.close()
#         conn.close()

#         # -------------------------
#         # Cleanup local file
#         # -------------------------
#         if os.path.exists(local_path):
#             os.remove(local_path)

#         print(f"✅ {label.upper()} anomaly saved to DB & S3")


#     # --------------------------------------------------
#     def run_inference(self):
#         if self.model is None:
#             self.load_model()

#         cap = cv2.VideoCapture(self.video_path)
#         if not cap.isOpened():
#             print("❌ Cannot open video")
#             return

#         fps = cap.get(cv2.CAP_PROP_FPS) or 30
#         delay = 1 / fps

#         print("🔥 Inference started")

#         while True:
#             with self._lock:
#                 if not self._running:
#                     break

#             start = time.time()
#             ok, frame = cap.read()
#             if not ok:
#                 break

#             results = self.model(frame, conf=0.25, verbose=False)[0]
#             self._update_detection(results)

#             annotated = results.plot()
#             self.latest_frame = annotated
#             self._frame_event.set()

#             time.sleep(max(0, delay - (time.time() - start)))

#         cap.release()
#         print("🛑 Inference stopped")

#     # --------------------------------------------------
#     def wait_for_frame(self, timeout=5):
#         return self._frame_event.wait(timeout)

#     # --------------------------------------------------
#     def get_status(self):
#         return self.detection_stats

#     # --------------------------------------------------
#     def get_history(self):
#         return self.history[-100:]
    

#     # # ------------------------------------------------- 
import time
import threading
from threading import Thread
import cv2
import uuid
import os
import boto3
import mysql.connector
from ultralytics import YOLO
from dotenv import load_dotenv

load_dotenv()


class Engine:
    def __init__(self, model_path: str, video_path: str):
        self.model_path = model_path
        self.video_path = video_path

        self.model = None
        self.latest_frame = None

        self._running = False
        self._lock = threading.Lock()
        self._frame_event = threading.Event()

        # Detection state
        self.last_seen = {"fire": 0, "smoke": 0}
        self.active_episode = {"fire": None, "smoke": None}
        self.frame_hits = {"fire": 0, "smoke": 0}
        self.alarm_triggered = {"fire": False, "smoke": False}

        # What UI reads
        self.detection_stats = {
            "fire": {"detected": False, "percentage": 0, "alarm": False},
            "smoke": {"detected": False, "percentage": 0, "alarm": False},
        }

    # --------------------------------------------------
    def load_model(self):
        print("📦 Loading YOLO model...")
        self.model = YOLO(self.model_path)
        print("✅ Model loaded")

    # --------------------------------------------------
    def is_running(self):
        with self._lock:
            return self._running

    # --------------------------------------------------
    def start(self):
        with self._lock:
            if self._running:
                return
            self._running = True

        Thread(target=self.run_inference, daemon=True).start()

    # --------------------------------------------------
    def stop(self):
        with self._lock:
            self._running = False

    # --------------------------------------------------
    def _update_detection(self, results):
        now = time.time()
        detected_labels = []

        # 1️⃣ Collect detections
        if results.boxes is not None:
            for box in results.boxes:
                conf = float(box.conf)
                name = self.model.names[int(box.cls)].lower()

                if conf < 0.3:
                    continue

                if "fire" in name:
                    detected_labels.append("fire")
                elif "smoke" in name:
                    detected_labels.append("smoke")

        # 2️⃣ Per label logic
        for label in ["fire", "smoke"]:
            stat = self.detection_stats[label]

            if label in detected_labels:
                self.frame_hits[label] += 1
            else:
                self.frame_hits[label] = 0

            # 🔹 Confirm detection after 5 frames
            if self.frame_hits[label] >= 5:
                self.last_seen[label] = now
                stat["detected"] = True

                if self.active_episode[label] is None:
                    self.active_episode[label] = now

                duration = now - self.active_episode[label]
                stat["percentage"] = min(int(duration * 10), 100)

                # 🔥 Alarm after 10 seconds
                if duration >= 10:
                    stat["alarm"] = True

                    if not self.alarm_triggered[label]:
                        self.alarm_triggered[label] = True
                        print(f"🚨 ALARM CONFIRMED for {label.upper()}")

                        Thread(
                            target=self._capture_and_store,
                            args=(label,),
                            daemon=True
                        ).start()

            # 🔻 Detection lost
            else:
                if stat["detected"] and (now - self.last_seen[label]) > 1:
                    # Reset episode
                    self.active_episode[label] = None
                    self.alarm_triggered[label] = False
                    self.frame_hits[label] = 0

                    stat.update({
                        "detected": False,
                        "percentage": 0,
                        "alarm": False,
                    })

    # --------------------------------------------------
    def _capture_and_store(self, label):
        print(f"📸 Capturing {label.upper()} frame")

        if self.latest_frame is None:
            return

        # Local temp save
        filename = f"{label}_{uuid.uuid4()}.jpg"
        temp_dir = "snapshots"
        os.makedirs(temp_dir, exist_ok=True)
        local_path = os.path.join(temp_dir, filename)

        cv2.imwrite(local_path, self.latest_frame)

        # Upload to S3
        s3 = boto3.client(
            "s3",
            aws_access_key_id=os.getenv("AWS_KEY"),
            aws_secret_access_key=os.getenv("AWS_SECRET"),
            region_name=os.getenv("AWS_REGION"),
        )

        bucket = os.getenv("AWS_BUCKET_NAME")
        s3.upload_file(
            local_path,
            bucket,
            filename,
            ExtraArgs={"ACL": "public-read"},
        )

        image_url = f"https://{bucket}.s3.{os.getenv('AWS_REGION')}.amazonaws.com/{filename}"

        print("📝 Inserting alarm record into DB")

        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
        )

        cursor = conn.cursor()
        now = time.strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            f"""
            INSERT INTO {os.getenv('DB_TABLE')}
            (
                date,
                `from`,
                `to`,
                project_id,
                project_name,
                anamoly_type,
                image_url
            )
            VALUES
            (CURDATE(), %s, %s, %s, %s, %s, %s)
            """,
            (
                now,
                now,
                "fire-smoke-detection",
                "Fire Smoke Detection",
                label.upper(),
                image_url,
            ),
        )

        conn.commit()
        cursor.close()
        conn.close()

        print(f"✅ {label.upper()} anomaly saved")

    # --------------------------------------------------
    def run_inference(self):
        if self.model is None:
            self.load_model()

        cap = cv2.VideoCapture(self.video_path)
        if not cap.isOpened():
            print("❌ Cannot open video")
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        delay = 1 / fps

        print("🔥 Inference started")

        while True:
            with self._lock:
                if not self._running:
                    break

            start = time.time()
            ok, frame = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            results = self.model(frame, conf=0.25, verbose=False)[0]
            self._update_detection(results)

            self.latest_frame = results.plot()
            self._frame_event.set()

            time.sleep(max(0, delay - (time.time() - start)))

        cap.release()
        print("🛑 Inference stopped")

    # --------------------------------------------------
    def wait_for_frame(self, timeout=5):
        return self._frame_event.wait(timeout)

    # --------------------------------------------------
    def get_status(self):
        return self.detection_stats
