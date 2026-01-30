import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import pyautogui
import subprocess
import time
import warnings
import ctypes
from ctypes import wintypes

warnings.filterwarnings('ignore')

# ====================== 1. Windows音量控制API（核心修复） ======================
user32 = ctypes.WinDLL('user32', use_last_error=True)
winmm = ctypes.WinDLL('winmm', use_last_error=True)
VK_VOLUME_UP = 0xAF  # 音量+按键码
VK_VOLUME_DOWN = 0xAE  # 音量-按键码


def press_volume_key(key):
    """模拟按下音量键（Windows系统级兼容）"""
    user32.keybd_event(key, 0, 0, 0)  # 按下
    time.sleep(0.05)
    user32.keybd_event(key, 0, 2, 0)  # 松开


# ====================== 2. 全局配置（触发条件优化） ======================
FIST_THRESHOLD = 0.4
INDEX_UP_THRESHOLD = 0.10  # 降低高度差阈值，更容易触发
INDEX_DOWN_THRESHOLD = 0.10
GESTURE_HOLD_TIME = 0.15  # 缩短触发延迟
COOLDOWN_TIME = 1.0  # 缩短冷却时间

last_gesture = None
gesture_start_time = 0
last_trigger_time = 0

# ====================== 3. 模型初始化 ======================
try:
    base_options = python.BaseOptions(model_asset_path='hand_landmarker.task')
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.3,
        min_tracking_confidence=0.3
    )
    hand_detector = vision.HandLandmarker.create_from_options(options)
except Exception as e:
    print(f"模型加载失败：{e}")
    exit(1)


# ====================== 4. 工具函数 ======================
def calculate_distance(landmark1, landmark2):
    return ((landmark1.x - landmark2.x) ** 2 + (landmark1.y - landmark2.y) ** 2) ** 0.5


def handle_gesture(gesture):
    global last_trigger_time
    if time.time() - last_trigger_time < COOLDOWN_TIME:
        return
    last_trigger_time = time.time()

    try:
        if gesture == "open_hand":
            print("[操作] 打开记事本")
            subprocess.Popen(["notepad.exe"], shell=True)
        elif gesture == "fist":
            print("[操作] 关闭记事本")
            subprocess.run(["taskkill", "/IM", "notepad.exe", "/F"], shell=True, capture_output=True)
        elif gesture == "index_up":
            print("[操作] 音量+")
            press_volume_key(VK_VOLUME_UP)  # 使用Windows API控制音量
        elif gesture == "index_down":
            print("[操作] 音量-")
            press_volume_key(VK_VOLUME_DOWN)
    except Exception as e:
        print(f"操作执行失败：{e}")


def recognize_gesture(hand_landmarks):
    if len(hand_landmarks) < 21:
        return "unknown"

    palm = hand_landmarks[0]
    index_tip = hand_landmarks[8]
    middle_tip = hand_landmarks[12]
    ring_tip = hand_landmarks[16]
    pinky_tip = hand_landmarks[20]

    # 1. 握拳判断
    four_fingers = [hand_landmarks[8], hand_landmarks[12], hand_landmarks[16], hand_landmarks[20]]
    finger_distances = [calculate_distance(tip, palm) for tip in four_fingers if calculate_distance(tip, palm) < 1.0]
    is_fist = len(finger_distances) == 4 and all(d < FIST_THRESHOLD for d in finger_distances)
    if is_fist:
        return "fist"

    # 2. 食指上指（优化判定）
    index_up = (
            (index_tip.y < palm.y - INDEX_UP_THRESHOLD) and  # 降低高度差要求
            (calculate_distance(index_tip, palm) > 0.15) and  # 确保食指伸直
            all(tip.y > palm.y - 0.05 for tip in [middle_tip, ring_tip, pinky_tip])  # 其他三指轻微下垂即可
    )
    if index_up:
        return "index_up"

    # 3. 食指下指（优化判定）
    index_down = (
            (index_tip.y > palm.y + INDEX_DOWN_THRESHOLD) and
            (calculate_distance(index_tip, palm) > 0.15) and
            all(tip.y < palm.y + 0.05 for tip in [middle_tip, ring_tip, pinky_tip])
    )
    if index_down:
        return "index_down"

    # 4. 五指张开
    all_fingers = [hand_landmarks[4], hand_landmarks[8], hand_landmarks[12], hand_landmarks[16], hand_landmarks[20]]
    all_distances = [calculate_distance(tip, palm) for tip in all_fingers if calculate_distance(tip, palm) < 1.0]
    is_open = len(all_distances) == 5 and all(d > 0.25 for d in all_distances)
    if is_open:
        return "open_hand"

    return "unknown"


# ====================== 5. 主程序 ======================
def main():
    global last_gesture, gesture_start_time
    print("=" * 60)
    print("✅ 手势控制工具（音量修复版）启动成功！")
    print("📌 操作说明：")
    print("  - 五指张开 → 打开记事本")
    print("  - 握拳 → 关闭记事本")
    print("  - 食指上指 → 系统音量+（已修复）")
    print("  - 食指下指 → 系统音量-（已修复）")
    print("  - 按 'q' 退出程序 | 操作冷却：1.0秒")
    print("=" * 60)

    FRONT_CAMERA_INDEX = 0
    cap = cv2.VideoCapture(FRONT_CAMERA_INDEX, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)

    if not cap.isOpened():
        print(f"❌ 错误：无法打开前置摄像头（索引{FRONT_CAMERA_INDEX}）！")
        return

    cv2.namedWindow("✨ 手势控制工具（音量修复版）", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("✨ 手势控制工具（音量修复版）", 900, 650)

    while True:
        ret, frame = cap.read()
        if not ret:
            print("⚠️ 警告：前置摄像头画面读取失败！")
            break

        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        gesture_text = "🟡 未识别手势"
        try:
            detection_result = hand_detector.detect(mp_image)
            if detection_result.hand_landmarks:
                hand_landmarks = detection_result.hand_landmarks[0]

                # 绘制关键点
                for idx, landmark in enumerate(hand_landmarks):
                    x = int(landmark.x * frame.shape[1])
                    y = int(landmark.y * frame.shape[0])
                    cv2.circle(frame, (x, y), 6, (0, 255, 0), -1)
                    cv2.putText(frame, str(idx), (x + 8, y + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1)

                # 识别手势
                current_gesture = recognize_gesture(hand_landmarks)
                gesture_map = {
                    "open_hand": "🟢 五指张开 → 打开记事本",
                    "fist": "🔴 握拳 → 关闭记事本",
                    "index_up": "🟡 食指上指 → 音量+",
                    "index_down": "🔵 食指下指 → 音量-",
                    "unknown": "🟡 未识别手势"
                }
                gesture_text = gesture_map[current_gesture]

                # 防误触触发
                if current_gesture == last_gesture and current_gesture != "unknown":
                    if time.time() - gesture_start_time >= GESTURE_HOLD_TIME:
                        handle_gesture(current_gesture)
                        gesture_start_time = time.time()
                else:
                    last_gesture = current_gesture
                    gesture_start_time = time.time()

        except Exception as e:
            pass

        # 绘制提示
        cv2.putText(frame, gesture_text, (60, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3, (255, 255, 0), 3)
        cv2.putText(frame, "按 'q' 退出 | 操作冷却：1.0秒", (60, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        cv2.imshow("✨ 手势控制工具（音量修复版）", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("\n👋 程序正常退出！")
            break

    cap.release()
    cv2.destroyAllWindows()
    hand_detector.close()


if __name__ == "__main__":
    main()