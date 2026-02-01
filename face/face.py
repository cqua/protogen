#!/usr/bin/env python
import time
import sys
import json
from os import listdir
from os.path import isfile
import RPi.GPIO as GPIO
from PIL import Image
from rgbmatrix import RGBMatrix, RGBMatrixOptions

def get_time_ms():
    return round(time.time() * 1000)

lastframe_t = get_time_ms()

#button setup
lastpress_t = -1
button_flags = 0
button_pins = [13,19,26]
button_delay = 300

def button_callback(channel):
    # set input timer
    global lastpress_t
    lastpress_t = get_time_ms()
    
    #set flag
    global button_flags
    global button_pins
    for i in range(len(button_pins)):
        if channel == button_pins[i]:
            button_flags = button_flags | (1 << i)

GPIO.setmode(GPIO.BCM)
for pin in button_pins:
    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
#    GPIO.add_event_detect(pin,GPIO.RISING,callback=button_callback,bouncetime=1000)

class AnimationFrame:
    duration = -1
    img = None

class Animation:
    name = ''
    chord_id = -1
    loop_start = -1
    loop_end = -1
    frames = None

    def load(filename):
        with open(filename) as f_in:
            data = json.load(f_in)
            anim = Animation()
            
            if 'name' in data:
                anim.name = data['name']
            if 'chord_id' in data:
                anim.chord_id = int(data['chord_id'])
            if 'loop_start' in data:
                anim.loop_start = int(data['loop_start'])
            if 'loop_end' in data:
                anim.loop_end = int(data['loop_end'])
           
            if anim.chord_id >= 0:
                images = dict()
                anim.frames = []
                for framedata in data['frames']:
                    image_file = 'animations/' + framedata['img']
                    if image_file not in images:
                        img = Image.open(image_file)
                        #img.thumbnail((matrix.width,matrix.height),Image.LANCZOS)
                        images[image_file] = img.convert('RGB')
                    frame = AnimationFrame()
                    frame.img = images[image_file]
                    if 'duration' in framedata:
                        frame.duration = int(framedata['duration'])
                    anim.frames.append(frame)
        return anim

# set up matrix
options = RGBMatrixOptions()
options.rows = 32
options.cols = 64
options.chain_length = 2
options.parallel = 1
options.hardware_mapping = 'regular'
matrix = RGBMatrix(options = options)

canvas = matrix.CreateFrameCanvas()

# load animations
animations = dict()
for item in listdir('animations'):
    if isfile('animations/' + item) and item.lower().endswith('.anim'):
        anim = Animation.load('animations/' + item)
        print('loaded animation [', anim.name, '] to chord_id ', anim.chord_id)
        animations[anim.chord_id] = anim

if not 0 in animations:
    print('no initial animation found (chord_id 0)')
    GPIO.cleanup()
    sys.exit(0)

cur_anim = animations[0]
print('playing animation [',cur_anim.name,']')

#display
try:
    cur_frame = 0
    frame_timer = 0
    while(True):
        # update time
        frame_t = round(time.time() * 1000)
        delta_t = frame_t - lastframe_t
        lastframe_t = frame_t

        #update input
        for pin in button_pins:
            if GPIO.input(pin):
                button_callback(pin)

        if lastpress_t > 0 and lastpress_t < lastframe_t - button_delay:
            if cur_anim.chord_id != button_flags:
                if button_flags in animations:
                    cur_anim = animations[button_flags]
                    print('playing animation [',cur_anim.name,']')
                else:
                    print('no animation for chord_id ', button_flags)
                cur_frame = 0
                frame_timer = 0
            button_flags = 0
            lastpress_t = -1

        # update animation
        frame_timer += delta_t
        canvas.SetImage(cur_anim.frames[cur_frame].img)
        matrix.SwapOnVSync(canvas, framerate_fraction = 5)
        
        if cur_anim.frames[cur_frame].duration > 0 and frame_timer >= cur_anim.frames[cur_frame].duration:
            cur_frame += 1
            if cur_frame >= len(cur_anim.frames):
                cur_frame = cur_anim.loop_start
            frame_timer = 0

        #sleep
        #time.sleep(.001)
except KeyboardInterrupt:
    GPIO.cleanup()
    sys.exit(0)
