import yaml, sys
p = "config.yaml"
conf = {}
try:
    with open(p,'r') as f:
        conf = yaml.safe_load(f) or {}
except:
    pass

conf.setdefault('servos', {})
conf['servos'].update({
    'pan': {'channel': 1, 'min_us': 580, 'center_us': 1790, 'max_us': 3000},
    'tilt':{'channel': 0, 'min_us': 1300, 'center_us': 1725, 'max_us': 2250}
})

with open(p,'w') as f:
    yaml.dump(conf, f)
print("WROTE", p)
