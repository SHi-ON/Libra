import urllib.request
import json


url = 'https://api.coindesk.com/v1/bpi/currentprice/btc.json'
response = urllib.request.urlopen(url)
data = json.loads(response.read())

print(data)
print(data['bpi']['USD']['rate'])

