// Runs the guard's fixed rules over cases. stdin: JSON array of {tool, args, cwd}; stdout: JSON array of verdicts.
import { plugin } from "bun";

// The guard imports omp packages for steps 2 and 3. Step 1 does not use them.
plugin({
	name: "omp-stub",
	setup(build) {
		build.module("@oh-my-pi/pi-ai", () => ({ loader: "object", exports: { createNativeJudge: undefined, completeSimple: undefined } }));
	},
});

const { localVerdict } = await import("../guard/auto-approve.ts");
const cases: { tool: string; args: Record<string, unknown>; cwd: string }[] = await Bun.stdin.json();
process.stdout.write(JSON.stringify(cases.map(c => localVerdict(c.tool, c.args, c.cwd))));
