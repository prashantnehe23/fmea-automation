import java.security.MessageDigest;
import java.util.Random;
import javax.crypto.Cipher;

public class Crypto {
    byte[] digest(byte[] data) throws Exception {
        return MessageDigest.getInstance("SHA-1").digest(data);
    }

    byte[] seal(byte[] data) throws Exception {
        Cipher c = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        return c.doFinal(data);
    }

    int generateNonce() {
        return new Random().nextInt();
    }
}
