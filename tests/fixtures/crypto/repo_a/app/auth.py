import hashlib
import random
import requests
from Crypto.Cipher import AES
from cryptography.hazmat.primitives.asymmetric import rsa


def hash_password(pw):
    return hashlib.md5(pw.encode()).hexdigest()


def make_session_token():
    return str(random.random())


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def fetch(url):
    return requests.get(url, verify=False)


def wrap(data):
    return AES.new(b"0123456789abcdef", AES.MODE_ECB).encrypt(data)
