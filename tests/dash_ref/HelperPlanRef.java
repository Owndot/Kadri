// P0-B NO-GO B4: Referenzmodell des gepinnten Helpers (de.evp.helfer.dash / dashdl, Pin im Helper-Harness) für Kadris
// Planfenster – AUSSERHALB von Kadris Entscheider. Gibt je Projektion (BaseURL-Auswahl) aus:
//  reps[i] = { i, excluded, first, count, init, urls[] }   (DashManifest.parse, wie HelperWin des Audits)
//  planTracks = Darstellungen des DashPlan (Profil + Plan) oder "error:<grund>"
//  engineTracks = Darstellungen der Download-Optionen des Helpers (DashEngine.options, privat – per Reflexion an einer
//                 Instanz ohne Konstruktor aufgerufen; nur das Feld random wird gesetzt). Das ist die Menge, die der Helfer
//                 tatsächlich speichern würde (z. B. nur AAC-LC). Der Helper wird nicht verändert.
//   java -cp <harness>/classes:<dieses-verzeichnis> HelperPlanRef <mpd-datei> <dokument-url> [FIRST|NULL|<auswahl>]
import de.evp.helfer.dash.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
public class HelperPlanRef {
  static String q(String s) { if (s == null) return "null"; StringBuilder b = new StringBuilder("\""); for (char c : s.toCharArray()) { if (c == '"' || c == '\\') b.append('\\'); if (c < 32) b.append(String.format("\\u%04x", (int) c)); else b.append(c); } return b.append('"').toString(); }
  static Object engine() throws Exception {
    Class<?> c = Class.forName("de.evp.helfer.dashdl.DashEngine");
    Field uf = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe"); uf.setAccessible(true);
    Object u = uf.get(null);
    Object e = u.getClass().getMethod("allocateInstance", Class.class).invoke(u, c);
    Field r = c.getDeclaredField("random"); r.setAccessible(true); r.set(e, new java.security.SecureRandom());
    return e;
  }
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
      String plan, eng;
      try {
        DashPlan p = DashPlan.build(m);
        TreeSet<Integer> pt = new TreeSet<>();
        for (DashPlan.Track t : p.video) pt.add(t.rep.index);
        for (DashPlan.Track t : p.audio) pt.add(t.rep.index);
        plan = pt.toString().replace(" ", "");
        try {
          Object e = engine();
          Method om = e.getClass().getDeclaredMethod("options", DashPlan.class, int[].class); om.setAccessible(true);
          List<?> opts = (List<?>) om.invoke(e, p, new int[0]);
          TreeSet<Integer> et = new TreeSet<>();
          for (Object x : opts) { Class<?> oc = x.getClass(); Field fv = oc.getDeclaredField("videoRep"), fa = oc.getDeclaredField("audioRep"); fv.setAccessible(true); fa.setAccessible(true);
            et.add(fv.getInt(x)); if (fa.getInt(x) >= 0) et.add(fa.getInt(x)); }
          eng = et.toString().replace(" ", "");
        } catch (InvocationTargetException ex) {
          Throwable c = ex.getCause(); String why = "stop";
          try { for (Field f : c.getClass().getDeclaredFields()) if (f.getType() == String.class) { f.setAccessible(true); why = String.valueOf(f.get(c)); break; } } catch (Exception ignore) {}
          eng = q("error:" + why);
        }
      } catch (DashException ex) { plan = q("error:" + ex.getMessage()); eng = plan; }
      o.append("],\"planTracks\":").append(plan).append(",\"engineTracks\":").append(eng).append('}');
    } catch (DashException e) { o.append("{\"error\":").append(q(e.getMessage())).append('}'); }
    System.out.println(o);
  }
}
