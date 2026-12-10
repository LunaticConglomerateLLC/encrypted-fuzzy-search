package efs.research;

import java.util.List;

/**
 * Usage: Main e1 &lt;surnames|given&gt; &lt;records&gt; &lt;seed&gt; &lt;queriesPerGroup&gt;
 * &lt;system,...&gt;
 */
public final class Main {
  private Main() {}

  public static void main(String[] args) throws Exception {
    if (args.length == 6 && args[0].equals("e1")) {
      E1Runner.run(
          args[1],
          Integer.parseInt(args[2]),
          Long.parseLong(args[3]),
          Integer.parseInt(args[4]),
          List.of(args[5].split(",")));
      return;
    }
    if (args.length == 3 && args[0].equals("e2pop")) {
      E2Population.run(args[1], Long.parseLong(args[2]));
      return;
    }
    System.err.println("usage: e1 <surnames|given> <records> <seed> <queriesPerGroup> <systems>");
    System.exit(2);
  }
}
