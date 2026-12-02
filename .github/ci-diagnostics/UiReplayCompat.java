/** Isolated compatibility-table witness; never supplied to ordinary applications. */
public final class UiReplayCompat {
    public static void main(String[] args) {
        System.out.println("UI_REPLAY_COMPAT " + java.util.Arrays.deepToString(
                com.gesher.server.gen.CompatChangeTable.CHANGES));
    }
}
