// Re-Audit P0-B B4: vollständige Helper-Projektionen unabhängig aufzählen (gepinnte Klassen de.evp.helfer.dash/dashdl).
// Eingabe: MPD, Dokument-URL, Liste von Auswahlen (eine je Zeile in einer Datei; "FIRST" erlaubt). Ausgabe je Auswahl eine
// JSON-Zeile: {sel, error | plan, options:[[v,a],...], reps:{i:{init,urls[]}} nur für Darstellungen in den Optionen}.
// Optionen = DashEngine.options (privat; Aufruf per Reflexion an einer Instanz ohne Konstruktor, Helper unverändert).
//   java -cp <harness>/classes:. HelperProj <mpd> <doc-url> <auswahl-datei>
import de.evp.helfer.dash.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
public class HelperProj {
  static String q(String s) { if (s == null) return "null"; StringBuilder b = new StringBuilder("\""); for (char c : s.toCharArray()) { if (c == '"' || c == '\\') b.append('\\'); if (c < 32) b.append(String.format("\\u%04x", (int) c)); else b.append(c); } return b.append('"').toString(); }
  static Object eng;
  static Object engine() throws Exception {
    if (eng != null) return eng;
    Class<?> c = Class.forName("de.evp.helfer.dashdl.DashEngine");
    Field uf = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe"); uf.setAccessible(true);
    Object u = uf.get(null);
    Object e = u.getClass().getMethod("allocateInstance", Class.class).invoke(u, c);
    Field r = c.getDeclaredField("random"); r.setAccessible(true); r.set(e, new java.security.SecureRandom());
    return eng = e;
  }
  public static void main(String[] a) throws Exception {
    byte[] body = Files.readAllBytes(Paths.get(a[0]));
    for (String sel : Files.readAllLines(Paths.get(a[2]))) {
      sel = sel.trim(); if (sel.isEmpty()) continue;
      StringBuilder o = new StringBuilder("{\"sel\":" + q(sel));
      try {
        BaseSelection bs = sel.equals("FIRST") ? BaseSelection.FIRST : sel.equals("NULL") ? null : BaseSelection.parse(sel);
        DashManifest m = DashManifest.parse(body, a[1], bs);
        DashPlan p = DashPlan.build(m);
        Method om = engine().getClass().getDeclaredMethod("options", DashPlan.class, int[].class); om.setAccessible(true);
        List<?> opts;
        try { opts = (List<?>) om.invoke(engine(), p, new int[0]); }
        catch (InvocationTargetException ex) { o.append(",\"error\":\"engine:" + ex.getCause().getClass().getSimpleName() + "\"}"); System.out.println(o); continue; }
        TreeSet<Integer> used = new TreeSet<>();
        o.append(",\"options\":[");
        boolean f = true;
        for (Object x : opts) { Class<?> oc = x.getClass(); Field fv = oc.getDeclaredField("videoRep"), fa = oc.getDeclaredField("audioRep"); fv.setAccessible(true); fa.setAccessible(true);
          int v = fv.getInt(x), au = fa.getInt(x); used.add(v); if (au >= 0) used.add(au);
          o.append(f ? "" : ",").append("[").append(v).append(",").append(au).append("]"); f = false; }
        o.append("],\"reps\":{");
        f = true;
        for (int i : used) { DashManifest.Representation r = m.reps.get(i);
          o.append(f ? "" : ",").append("\"").append(i).append("\":{\"first\":").append(r.first).append(",\"count\":").append(r.count).append(",\"init\":").append(q(r.initUrl)).append(",\"urls\":[");
          for (int k = 0; k < r.count && k < 3000; k++) { if (k > 0) o.append(','); o.append(q(r.segment(k).url)); }
          o.append("]}"); f = false; }
        o.append("}}");
      } catch (DashException e) { o.append(",\"error\":" + q(e.getMessage()) + "}"); }
      catch (IllegalArgumentException e) { o.append(",\"error\":" + q("sel:" + e.getMessage()) + "}"); }
      System.out.println(o);
    }
  }
}
