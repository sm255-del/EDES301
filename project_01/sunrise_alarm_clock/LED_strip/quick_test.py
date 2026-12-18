import time, opc
client = opc.Client('localhost:7890')
print('connected' if client.can_connect() else 'NOT connected')
while True:
    client.put_pixels([(40, 40, 40)] * 5, channel=0)
    time.sleep(0.1)
