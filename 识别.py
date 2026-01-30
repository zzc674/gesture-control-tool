import cv2

def detect_cameras():
    """检测所有可用摄像头并输出索引"""
    available_cameras = []
    # 检测前10个索引（足够覆盖绝大多数设备）
    for i in range(10):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            available_cameras.append(i)
            print(f"✅ 摄像头索引 {i}：可用")
            cap.release()
        else:
            print(f"❌ 摄像头索引 {i}：不可用")
    return available_cameras

if __name__ == "__main__":
    cameras = detect_cameras()
    if cameras:
        print(f"\n推荐使用前置摄像头索引：{cameras[0]}（通常是内置前置）")
    else:
        print("\n未检测到任何摄像头！")