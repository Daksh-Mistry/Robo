# smoke_test.py
from components.ui import vision_capture
from components.ai import detection_mocker

print("vision capture initialized ok:", vision_capture.is_mock() is not None)
print("sample detections:", detection_mocker.get_detections())
