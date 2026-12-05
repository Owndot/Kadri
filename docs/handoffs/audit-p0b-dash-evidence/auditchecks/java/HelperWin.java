// Audit P0-B B4: Planfenster und Stückadressen aus dem gepinnten Helper-Modell (de.evp.helfer.dash, Pin 6e553fc) als JSON.
//   java -cp <harness>/classes:. HelperWin <mpd-datei> <dokument-url> [FIRST|NULL|<auswahl>]
import de.evp.helfer.dash.*;
import java.nio.file.*;
public class HelperWin {
  static String q(String s) { if (s == null) return "null"; StringBuilder b = new StringBuilder("\""); for (char c : s.toCharArray()) { if (c == '"' || c == '\\') b.append('\\'); if (c < 32) b.append(String.format("\\u%04x", (int) c)); else b.append(c); } return b.append('"').toString(); }
  public static void main(String[] a) throws Exception {
    byte[] body = Files.readAllBytes(Paths.get(a[0]));
    String mode = a.length > 2 ? a[2] : "FIRST";
    BaseSelection sel = mode.equals("NULL") ? null : mode.equals("FIRST") ? BaseSelection.FIRST : BaseSelection.parse(mode);
    StringBuilder o = new StringBuilder();
    try {
      DashManifest m = DashManifest.parse(body, a[1], sel);
      o.append("{\"reps\":[");
      for (int k = 0; k < m.reps.size(); k++) {
        DashManifest.Representation r = m.reps.get(k);
        if (k > 0) o.append(',');
        o.append("{\"i\":").append(r.index).append(",\"excluded\":").append(q(r.excluded)).append(",\"first\":").append(r.first).append(",\"count\":").append(r.count)
         .append(",\"init\":").append(q(r.initUrl)).append(",\"urls\":[");
        if (r.excluded == null) for (int i = 0; i < r.count && i < 5000; i++) { if (i > 0) o.append(','); o.append(q(r.segment(i).url)); }
        o.append("]}");
      }
      String plan; try { DashPlan p = DashPlan.build(m); StringBuilder pb = new StringBuilder("["); boolean f = true;
        for (DashPlan.Track t : p.video) { pb.append(f ? "" : ",").append(t.rep.index); f = false; }
        for (DashPlan.Track t : p.audio) { pb.append(f ? "" : ",").append(t.rep.index); f = false; }
        plan = pb.append("]").toString(); } catch (DashException e) { plan = q("error:" + e.getMessage()); }
      o.append("],\"planTracks\":").append(plan).append('}');
    } catch (DashException e) { o.append("{\"error\":").append(q(e.getMessage())).append('}'); }
    System.out.println(o);
  }
}
