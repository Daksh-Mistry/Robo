# Robust PCA9685 test - tries multiple APIs and prints object info
import time, sys
from components.hardware.pca9685 import create_pca

def us_to_16bit(us):
    return int((us / 20000.0) * 65535)

def us_to_12bit(us):
    return int((us / 20000.0) * 4095)

print("Initializing PCA9685...")
pca = create_pca()
print("PCA object type:", type(pca))
print("dir(pca):")
print(sorted([x for x in dir(pca) if not x.startswith('_')]))

# try to find channels attr
ch = 0
print("\n--- Attempting different control methods on channel", ch, "---\n")

sequence = (1000, 1500, 2000, 1500)

# 1) try channels[].duty_cycle (Adafruit-style high-res)
try:
    if hasattr(pca, "channels"):
        print("Found 'channels' attribute; trying channels[].duty_cycle path.")
        for us in sequence:
            duty = us_to_16bit(us)
            print(f" -> setting {us}us -> duty {duty}")
            pca.channels[ch].duty_cycle = duty
            time.sleep(1)
        print("Succeeded via channels[].duty_cycle.")
        sys.exit(0)
except Exception as e:
    print("channels[].duty_cycle attempt failed:", repr(e))

# 2) try set_pwm(channel, on, off) (Adafruit library with 12-bit)
try:
    if hasattr(pca, "set_pwm"):
        print("Found 'set_pwm'; trying set_pwm(channel, on, off).")
        for us in sequence:
            off = us_to_12bit(us)
            print(f" -> setting {us}us -> set_pwm({ch}, 0, {off})")
            pca.set_pwm(ch, 0, off)
            time.sleep(1)
        print("Succeeded via set_pwm.")
        sys.exit(0)
except Exception as e:
    print("set_pwm attempt failed:", repr(e))

# 3) try set_pwm_duty or set_duty (some wrappers)
for candidate in ("set_pwm_duty","set_duty","duty","set_channel_duty"):
    try:
        if hasattr(pca, candidate):
            print(f"Found '{candidate}'; trying it.")
            func = getattr(pca, candidate)
            for us in sequence:
                duty16 = us_to_16bit(us)
                try:
                    print(f" -> calling {candidate}({ch}, {duty16})")
                    func(ch, duty16)
                except TypeError:
                    duty12 = us_to_12bit(us)
                    print(f" -> calling {candidate}({ch}, {duty12})")
                    func(ch, duty12)
                time.sleep(1)
            print(f"Succeeded via {candidate}.")
            sys.exit(0)
    except Exception as e:
        print(f"{candidate} attempt failed:", repr(e))

# 4) Last resort: show helpful info and exit
print("\nNo supported control method detected. Here are hints:")
print(" - If the PCA board needs external servo power: check V+ and common ground with Pi.")
print(" - Look in components/hardware/pca9685.py to see how create_pca() returns its API.")
print(" - Share the above 'dir(pca)' output and I will tell you exactly what calls to use.")
