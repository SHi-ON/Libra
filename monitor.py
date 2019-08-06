import requests

url = 'https://api.coindesk.com/v1/bpi/currentprice/btc.json'
response = requests.get(url=url)
data = response.json()

print(data)
print( '=' * 30)
print('Current price: ${}'.format(data['bpi']['USD']['rate'][:-2]))

