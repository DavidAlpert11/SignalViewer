import { describe, expect, it } from "vitest";
import { commandText, newSetupStudy, setFarmOptions, setRun } from "./setup";

/** C2-C5: a farm's round - its time limit, what the submit's return means, a failure marker, the queue check, cancel. */
describe("C2-C5: how a farm's round ends", () => {
  const farm = () => setRun(newSetupStudy("Farm"), { where: "farm", command: "sbatch --job-name {{run_id}} run.sh {{params_file}}" });

  it("writes only what is asked, and takes a key away when it is back to the default", () => {
    let s = setFarmOptions(farm(), { roundTimeout: 3600, returns: "queued", failedGlob: " results/{{run_id}}.failed ",
      poll: "squeue -h -o %j", pollMatch: "{{run_id}}", cancel: "scancel --name {{run_id}}" });
    const l = s.launcher!;
    expect(l.status?.timeout_s).toBe(3600);
    expect(l.status?.failed_glob).toBe("results/{{run_id}}.failed");
    expect(l.submit_returns).toBe("queued");
    expect(l.poll).toEqual({ command: ["squeue", "-h", "-o", "%j"], match: "{{run_id}}" });
    expect(l.cancel).toEqual(["scancel", "--name", "{{run_id}}"]);
    expect(l.submit_mode).toBe("run");                                    // untouched
    s = setFarmOptions(s, { roundTimeout: null, returns: "done", failedGlob: "", poll: "", cancel: "" });
    expect(s.launcher?.status?.timeout_s).toBeUndefined();
    expect(s.launcher?.status?.failed_glob).toBeUndefined();
    expect(s.launcher?.submit_returns).toBe("done");                    // D4: a farm says so in the file
    expect(s.launcher?.poll).toBeUndefined();
    expect(s.launcher?.cancel).toBeUndefined();
  });

  it("keeps a queue check written as one line in the study file", () => {
    const s = { ...farm(), launcher: { ...farm().launcher, poll: "squeue -h -o %j" } };
    expect(commandText(s.launcher.poll as string)).toBe("squeue -h -o %j");
    const t = setFarmOptions(s, { pollMatch: "sv_{{run_id}}" });
    expect(t.launcher?.poll).toEqual({ command: "squeue -h -o %j", match: "sv_{{run_id}}" });
    expect(commandText(["job", "view", "a b"])).toBe('job view "a b"');
  });
});
