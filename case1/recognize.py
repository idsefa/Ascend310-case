import cv2
import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta
import insightface

try:
    from ascend_recognizer import AscendRecognizer
except ImportError as e:
    AscendRecognizer = None
    ASCEND_IMPORT_ERROR = e  # Import the Ascend-specific recognizer

# Initialize the face analysis model for CPU
app = insightface.app.FaceAnalysis(providers=['CPUExecutionProvider'])
app.prepare(ctx_id=0, det_size=(640, 640))

ATTENDANCE_COOLDOWN_SECONDS = 60

def load_model(model_path='data/faces.npz'):
    """
    Loads the face recognition model from a .npz file.
    """
    try:
        data = np.load(model_path, allow_pickle=True)
        print(f"[DEBUG] 成功加载模型文件: {model_path}")
        encodings = data['encodings']
        names = data['names']
        print(f"[DEBUG] 加载了 {len(encodings)} 个用户的人脸编码")
        for i, (encoding, name) in enumerate(zip(encodings, names)):
            print(f"[DEBUG] 用户{i}: {name}, 编码维度: {len(encoding) if hasattr(encoding, '__len__') else 'N/A'}")
        return encodings, names
    except FileNotFoundError:
        print(f"[DEBUG] 模型文件未找到: {model_path}")
        return [], []
    except Exception as e:
        print(f"[DEBUG] 加载模型时出错: {e}")
        return [], []

def recognize_face(use_ascend=False):
    recent_attendance = {}  # To store {user_id: last_attendance_time}
    # Path to the CSV file for attendance
    attendance_csv_path = 'data/attendance.csv'

    # Create the attendance CSV file with headers if it doesn't exist
    if not os.path.exists(attendance_csv_path):
        df_attendance = pd.DataFrame(columns=['ID', 'Name', 'Timestamp'])
        df_attendance.to_csv(attendance_csv_path, index=False)
        print(f"[DEBUG] 创建考勤文件: {attendance_csv_path}")

    if use_ascend:
        if AscendRecognizer is None:
            print(f"Cannot use Ascend platform: {ASCEND_IMPORT_ERROR}")
            return
        # Initialize Ascend Recognizer
        try:
            ascend_recognizer = AscendRecognizer(model_path='data/face_recognition_model.om')
            ascend_recognizer.initialize()
            print("[DEBUG] 昇腾识别器初始化成功")
        except Exception as e:
            print(f"Failed to initialize Ascend recognizer: {e}")
            return
    else:
        # Load the model for CPU
        known_face_encodings, known_face_names = load_model()
        if len(known_face_encodings) == 0:
            print("No registered users found or model not saved. Please register a face and save the model first.")
            return

    # Load user data to get IDs
    users_csv_path = 'data/users.csv'
    if not os.path.exists(users_csv_path):
        print("users.csv not found. Cannot map names to IDs.")
        return
    df_users = pd.read_csv(users_csv_path).set_index('Name')
    print(f"[DEBUG] 加载用户数据: {len(df_users)} 个用户")

    # Start video capture
    cap = cv2.VideoCapture(0)
    print("[DEBUG] 开始视频捕获，按 'q' 退出")

    while True:
        # Capture frame-by-frame
        ret, frame = cap.read()
        if not ret:
            print("[DEBUG] 无法读取摄像头画面")
            break

        if use_ascend:
            faces = app.get(frame)
            if faces:
                face_encodings = [face.embedding for face in faces]
                print(f"[DEBUG] 昇腾平台检测到 {len(faces)} 张人脸")
                # For simplicity, let's process one face at a time
                result = ascend_recognizer.recognize(face_encodings[0])
                print("Ascend NPU result:", result)

        else:
            faces = app.get(frame)
            if faces:
                print(f"[DEBUG] CPU平台检测到 {len(faces)} 张人脸")
            
            for face_idx, face in enumerate(faces):
                face_encoding = face.embedding
                print(f"[DEBUG] 处理第{face_idx+1}张人脸，编码维度: {face_encoding.shape}")
                
                # See if the face is a match for the known face(s)
                distances = []
                valid_matches = 0
                
                for i, known_encoding in enumerate(known_face_encodings):
                    # Ensure both encodings have the same dimension
                    if len(known_encoding) == len(face_encoding):
                        distance = np.linalg.norm(known_encoding - face_encoding)
                        distances.append(distance)
                        valid_matches += 1
                        print(f"[DEBUG] 与用户{i}({known_face_names[i]})的距离: {distance:.4f}, 已知编码维度: {len(known_encoding)}")
                    else:
                        distances.append(float('inf'))  # Invalid match
                        print(f"[DEBUG] 维度不匹配 - 当前编码: {len(face_encoding)}, 已知编码{i}({known_face_names[i]}): {len(known_encoding)}")
                
                print(f"[DEBUG] 有效匹配数量: {valid_matches}/{len(known_face_encodings)}")
                
                if not distances:
                    print("[DEBUG] 没有可比较的编码")
                    continue
                    
                distances = np.array(distances)
                min_distance_idx = np.argmin(distances)
                min_distance = distances[min_distance_idx]
                print(f"[DEBUG] 最小距离: {min_distance:.4f}, 对应用户索引: {min_distance_idx}, 用户名: {known_face_names[min_distance_idx] if min_distance_idx < len(known_face_names) else 'N/A'}")

                name = "Unknown"
                user_id = -1
                threshold = 15.0  # Increased significantly to handle larger distances

                if min_distance < threshold:  # Threshold for recognition (adjusted for better matching)
                    name = known_face_names[min_distance_idx]
                    print(f"[DEBUG] 识别成功! 阈值: {threshold}, 实际距离: {min_distance:.4f}, 识别为: {name}")
                    try:
                        user_id = int(df_users.loc[name, 'ID'])
                        print(f"[DEBUG] 用户ID: {user_id}")
                    except KeyError:
                        user_id = -1
                        print(f"[DEBUG] 在用户数据中未找到用户: {name}")

                    now = datetime.now()
                    if user_id in recent_attendance:
                        last_time = recent_attendance[user_id]
                        time_diff = (now - last_time).total_seconds()
                        if time_diff < ATTENDANCE_COOLDOWN_SECONDS:
                            print(f"[DEBUG] 考勤冷却中，距离上次考勤 {time_diff:.1f} 秒，需要等待 {ATTENDANCE_COOLDOWN_SECONDS} 秒")
                            continue

                    recent_attendance[user_id] = now
                    timestamp = now.strftime("%Y-%m-%d %H:%M:%S")
                    df_attendance = pd.read_csv(attendance_csv_path)
                    new_attendance = pd.DataFrame([{'ID': user_id, 'Name': name, 'Timestamp': timestamp}])
                    df_attendance = pd.concat([df_attendance, new_attendance], ignore_index=True)
                    df_attendance.to_csv(attendance_csv_path, index=False)
                    print(f"Attendance taken for {name} at {timestamp}")
                    print(f"[DEBUG] 考勤记录已保存")
                else:
                    print(f"[DEBUG] 识别失败! 阈值: {threshold}, 实际距离: {min_distance:.4f}, 标记为: Unknown")

                # Draw a box around the face and display the name
                bbox = face.bbox.astype(int)
                cv2.rectangle(frame, (bbox[0], bbox[1]), (bbox[2], bbox[3]), (0, 0, 255), 2)
                # 显示距离信息
                display_text = f"{name} (d:{min_distance:.3f})"
                cv2.putText(frame, display_text, (bbox[0], bbox[1] - 10), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)

        # Display the resulting frame
        cv2.imshow('Attendance - Press Q to Quit', frame)

        # Quit if 'q' is pressed
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("[DEBUG] 用户退出程序")
            break

    # When everything is done, release the capture
    cap.release()
    cv2.destroyAllWindows()
    print("[DEBUG] 资源已释放")

if __name__ == '__main__':
    # Set use_ascend to False to use the CPU
    recognize_face(use_ascend=False)