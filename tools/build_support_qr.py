"""Build the public receiving-address QR. Never a private key or transfer request."""
from pathlib import Path
import hashlib
import qrcode
ADDRESS='TSj1syGtYkneU8Vz3ViFfbVmGLVRuMBd9d'
def validate_address(address):
 alphabet='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
 number=0
 for char in address:number=number*58+alphabet.index(char)
 decoded=number.to_bytes((number.bit_length()+7)//8,'big')
 decoded=b'\0'*(len(address)-len(address.lstrip('1')))+decoded
 if len(decoded)!=25 or decoded[0]!=0x41 or hashlib.sha256(hashlib.sha256(decoded[:-4]).digest()).digest()[:4]!=decoded[-4:]:raise ValueError('Invalid TRON Base58Check address')
validate_address(ADDRESS)
qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=12,border=4)
qr.add_data(ADDRESS);qr.make(fit=True)
path=Path(__file__).resolve().parents[1]/'docs/assets/support-usdt-trc20.png'
qr.make_image(fill_color='black',back_color='white').save(path)
print('Built public TRC20 receiving-address QR; Base58Check checksum verified.')
