using System.Security.Cryptography;

class Keys
{
    byte[] Fingerprint(byte[] d)
    {
        return SHA1.Create().ComputeHash(d);
    }

    byte[] Derive(string pw, byte[] salt)
    {
        return new Rfc2898DeriveBytes(pw, salt, 1000).GetBytes(32);
    }

    RSA NewRsa()
    {
        return new RSACryptoServiceProvider(2048);
    }
}
