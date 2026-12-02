from ev3dev2.motor import MoveTank, OUTPUT_A, OUTPUT_B, SpeedPercent
from ev3dev2.sensor.lego import ColorSensor, UltrasonicSensor, GyroSensor
from ev3dev2.sensor import INPUT_1, INPUT_2, INPUT_3
from ev3dev2.sound import Sound
import time

tank = MoveTank(OUTPUT_A, OUTPUT_B)
color = ColorSensor(INPUT_1)
us = UltrasonicSensor(INPUT_2)
gyro = GyroSensor(INPUT_3)
sound = Sound()

turn_count = 0

NEAR_DISTANCE = 32
STOP_OBSTACLE_DISTANCE = 9
blue_found = False
start_time = 0.0
last_diag = 0.0
desired_heading = 0.0


def read_rgb():
    r, g, b = color.rgb
    if max(r, g, b) > 255:
        r = r / 4.0
        g = g / 4.0
        b = b / 4.0
    return r, g, b


def is_blue():
    global last_diag

    r, g, b = read_rgb()
    c_val = color.color

    now = time.time()
    if (b > 35 or g > 45) and (now - last_diag > 0.25):
        print("Датчик RGB=(%.0f, %.0f, %.0f) | color=%s" % (r, g, b, str(c_val)))
        last_diag = now

    # Ціль: синій куб #0facf0ff -> RGB (15, 172, 240).
    # Фіолетовий/рожевий (наприклад 91, 8, 114) має низький g і вищий r -> відсікаємо
    not_purple_pink_red = (r < 85) and (b > r + 35)
    has_cyan_blue = (b >= 110) and (g >= 75)

    if not_purple_pink_red and has_cyan_blue:
        print("ЗНАЙДЕНО ЦІЛЬ #0facf0ff! RGB=(%.0f, %.0f, %.0f) | color=%s" % (r, g, b, str(c_val)))
        return True

    return False


def check_blue_burst(attempts=6, delay=0.02):
    for _ in range(attempts):
        if is_blue():
            return True
        time.sleep(delay)
    return False


def get_distance():
    values = []

    for _ in range(2):
        d = us.distance_centimeters
        if d > 0:
            values.append(d)
        time.sleep(0.01)

    if not values:
        return 100

    values.sort()
    return values[len(values) // 2]


def drive_straight(base_speed=24):
    err = desired_heading - gyro.angle
    correction = max(-8, min(8, err * 0.65))
    left = max(8, min(36, base_speed + correction))
    right = max(8, min(36, base_speed - correction))

    tank.on(SpeedPercent(left), SpeedPercent(right))


def rotate_by_heading(delta_deg):
    global desired_heading

    target = desired_heading + delta_deg
    direction = 1 if delta_deg > 0 else -1
    start = time.time()

    while abs(target - gyro.angle) > 1.5 and time.time() - start < 3.5:
        if is_blue():
            tank.off()
            desired_heading = gyro.angle
            return True
        rem = abs(target - gyro.angle)
        speed = 16 if rem > 20 else 8
        tank.on(SpeedPercent(speed * direction), SpeedPercent(-speed * direction))
        time.sleep(0.01)

    tank.off()
    time.sleep(0.12)
    desired_heading = target
    return False


def avoid_obstacle():
    global turn_count

    tank.off()
    time.sleep(0.08)

    if check_blue_burst(attempts=6, delay=0.02):
        return True

    turn_count += 1

    if turn_count <= 2:
        if rotate_by_heading(90):
            return True
    else:
        if rotate_by_heading(-90):
            return True

    end_fwd = time.time() + 0.25
    while time.time() < end_fwd and (time.time() - start_time) < 90:
        if is_blue():
            tank.off()
            return True
        drive_straight(base_speed=20)
        time.sleep(0.015)

    tank.off()
    time.sleep(0.08)
    return False


try:
    gyro.reset()
    time.sleep(0.2)
    desired_heading = gyro.angle
    start_time = time.time()

    while time.time() - start_time < 90:
        if is_blue():
            blue_found = True
            break

        distance = get_distance()

        if distance < NEAR_DISTANCE:
            drive_straight(base_speed=14)
            if check_blue_burst(attempts=4, delay=0.015):
                blue_found = True
                break

            if distance < STOP_OBSTACLE_DISTANCE:
                if avoid_obstacle():
                    blue_found = True
                    break
        else:
            drive_straight(base_speed=24)

        time.sleep(0.015)

finally:
    tank.off()

elapsed = time.time() - start_time
print("Час роботи: %.1f с" % elapsed)

if blue_found:
    print("Синій куб знайдено")
    sound.beep()
    time.sleep(0.2)
    sound.beep()
elif elapsed >= 90:
    print("Час вийшов")
else:
    print("Програму завершено без виявлення синього куба")
