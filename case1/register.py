import cv2
import os
import pandas as pd
import insightface
import numpy as np

# Initialize the face analysis model
app = insightface.app.FaceAnalysis(providers=['CPUExecutionProvider'])
app.prepare(ctx_id=0, det_size=(640, 640))

def register_face():
    # Create the 'images' directory if it doesn't exist
    if not os.path.exists('images'):
        os.makedirs('images')
        print("[DEBUG] 创建images目录")

    # Create the 'data' directory if it doesn't exist
    if not os.path.exists('data'):
        os.makedirs('data')
        print("[DEBUG] 创建data目录")

    # Path to the CSV file
    csv_path = 'data/users.csv'

    # Create the CSV file with headers if it doesn't exist
    if not os.path.exists(csv_path):
        df = pd.DataFrame(columns=['ID', 'Name', 'FaceEncoding'])
        df.to_csv(csv_path, index=False)
        print(f"[DEBUG] 创建用户数据文件: {csv_path}")

    # Start video capture
    cap = cv2.VideoCapture(0)
    print("[DEBUG] 开始视频捕获，按空格键拍照注册")

    # Get user's name
    name = input("Enter your name: ")
    print(f"[DEBUG] 注册用户: {name}")

    # Create a unique ID
    df = pd.read_csv(csv_path)
    if df.empty:
        user_id = 1
    else:
        user_id = df['ID'].max() + 1
    print(f"[DEBUG] 分配用户ID: {user_id}")

    while True:
        # Capture frame-by-frame
        ret, frame = cap.read()
        if not ret:
            print("[DEBUG] 无法读取摄像头画面")
            break

        # Display the resulting frame
        cv2.imshow('Register Face - Press Space to Capture', frame)

        # Wait for the spacebar to be pressed
        if cv2.waitKey(1) & 0xFF == ord(' '):
            print("[DEBUG] 用户按下空格键，开始人脸检测")
            # Save the captured image
            image_path = f'images/{user_id}_{name}.jpg'
            cv2.imwrite(image_path, frame)
            print(f"[DEBUG] 保存图片: {image_path}")

            # Find face locations and encodings
            faces = app.get(frame)
            print(f"[DEBUG] 检测到 {len(faces)} 张人脸")
            
            if faces:
                # Assume only one face is in the frame
                face_encoding = faces[0].embedding
                print(f"[DEBUG] 提取人脸编码，维度: {face_encoding.shape}")
                print(f"[DEBUG] 编码数据类型: {type(face_encoding)}")
                print(f"[DEBUG] 编码前5个值: {face_encoding[:5]}")

                # Convert to list for CSV storage
                encoding_list = face_encoding.tolist()
                print(f"[DEBUG] 转换为列表格式，长度: {len(encoding_list)}")

                # Add the new user to the DataFrame
                new_user = pd.DataFrame([{'ID': user_id, 'Name': name, 'FaceEncoding': [encoding_list]}])
                df = pd.concat([df, new_user], ignore_index=True)
                df.to_csv(csv_path, index=False)
                print(f"[DEBUG] 用户数据已保存到CSV文件")

                print(f"Face registered for {name} with ID {user_id}")
                print(f"[DEBUG] 注册完成 - 用户: {name}, ID: {user_id}, 编码维度: {len(encoding_list)}")
                break
            else:
                print("No face detected. Please try again.")
                print("[DEBUG] 未检测到人脸，请重试")

        # Quit if 'q' is pressed
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("[DEBUG] 用户退出注册")
            break

    # When everything is done, release the capture
    cap.release()
    cv2.destroyAllWindows()
    print("[DEBUG] 资源已释放")

if __name__ == '__main__':
    register_face()