import pandas as pd
import numpy as np
import ast

def save_model():
    # Load the CSV file
    csv_path = 'data/users.csv'
    print(f"[DEBUG] 开始加载用户数据文件: {csv_path}")
    
    try:
        df = pd.read_csv(csv_path)
        print(f"[DEBUG] 成功加载CSV文件，包含 {len(df)} 条用户记录")
    except FileNotFoundError:
        print(f"[DEBUG] 错误：找不到文件 {csv_path}")
        print("No users found. Please register users first.")
        return
    except Exception as e:
        print(f"[DEBUG] 加载CSV文件时出错: {e}")
        return

    if df.empty:
        print("[DEBUG] CSV文件为空，没有用户数据")
        print("No users found. Please register users first.")
        return

    # Extract face encodings and names
    names = []
    encodings = []
    
    print(f"[DEBUG] 开始处理用户数据...")
    
    for index, row in df.iterrows():
        try:
            name = row['Name']
            encoding_str = row['FaceEncoding']
            print(f"[DEBUG] 处理用户 {index+1}/{len(df)}: {name}")
            print(f"[DEBUG] 原始编码字符串长度: {len(str(encoding_str))}")
            
            # Parse the string representation of the list
            encoding_list = ast.literal_eval(encoding_str)
            print(f"[DEBUG] 解析后编码类型: {type(encoding_list)}")
            
            # Convert to numpy array
            encoding_array = np.array(encoding_list)
            print(f"[DEBUG] 编码数组维度: {encoding_array.shape}")
            print(f"[DEBUG] 编码数组数据类型: {encoding_array.dtype}")
            print(f"[DEBUG] 编码前5个值: {encoding_array[:5]}")
            
            names.append(name)
            encodings.append(encoding_array)
            print(f"[DEBUG] 成功添加用户 {name} 的编码")
            
        except Exception as e:
            print(f"[DEBUG] 处理用户 {row.get('Name', 'Unknown')} 时出错: {e}")
            continue
    
    print(f"[DEBUG] 总共处理了 {len(encodings)} 个有效编码")
    
    if not encodings:
        print("[DEBUG] 没有有效的编码数据")
        print("No valid encodings found.")
        return
    
    # Convert to numpy arrays
    names_array = np.array(names)
    encodings_array = np.array(encodings, dtype=object)  # Use object dtype for variable-length arrays
    
    print(f"[DEBUG] 名称数组形状: {names_array.shape}")
    print(f"[DEBUG] 编码数组形状: {encodings_array.shape}")
    print(f"[DEBUG] 编码数组数据类型: {encodings_array.dtype}")
    
    # Save to .npz file
    model_path = 'data/face_model.npz'
    try:
        np.savez(model_path, names=names_array, encodings=encodings_array)
        print(f"[DEBUG] 模型已保存到: {model_path}")
        print(f"Model saved to {model_path}")
        print(f"[DEBUG] 保存完成 - 包含 {len(names)} 个用户的人脸模型")
    except Exception as e:
        print(f"[DEBUG] 保存模型时出错: {e}")
        print(f"Error saving model: {e}")

if __name__ == '__main__':
    save_model()