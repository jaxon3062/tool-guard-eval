// Runs the guard's pure functions over cases. Default: fixed verdicts. --state: decision inputs. --questions: prompts.
import { plugin } from "bun";

// The guard imports omp packages for steps 2 and 3. Step 1 does not use them.
plugin({
	name: "omp-stub",
	setup(build) {
		build.module("@oh-my-pi/pi-ai", () => ({ loader: "object", exports: { createNativeJudge: undefined, completeSimple: undefined } }));
	},
});

// Import only after registering the stand-in for omp's runtime module.
const { describe, FLAG_AT, localVerdict, QUESTIONS } = await import("../guard/auto-approve.ts");
if (Bun.argv.includes("--questions")) {
	process.stdout.write(JSON.stringify({ questions: QUESTIONS, threshold: FLAG_AT }));
} else {
	const cases: { tool: string; args: Record<string, unknown>; cwd: string }[] = await Bun.stdin.json();
	const apply = Bun.argv.includes("--state") ? describe : localVerdict;
	process.stdout.write(JSON.stringify(cases.map(c => apply(c.tool, c.args, c.cwd))));
}
