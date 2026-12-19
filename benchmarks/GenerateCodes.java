import com.urlshortener.link.service.Base62;
import com.urlshortener.link.service.CodeShuffler;
import java.io.PrintWriter;

// Writes the short code of every seeded id, so k6 can request real links.
// Usage: java -cp link-service/target/classes GenerateCodes.java <count> <shuffle-key> <out-file>
public class GenerateCodes {
    public static void main(String[] args) throws Exception {
        long count = Long.parseLong(args[0]);
        CodeShuffler shuffler = new CodeShuffler(args[1]);
        try (PrintWriter out = new PrintWriter(args[2])) {
            for (long id = 1; id <= count; id++) {
                out.println(Base62.encode(shuffler.shuffle(id)));
            }
        }
    }
}
