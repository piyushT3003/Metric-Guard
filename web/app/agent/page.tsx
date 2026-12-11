import {Agent} from "../../components/Agent"
export default function Page(){return <><div className="kicker">AUTONOMOUS AUDITS</div><h1>Agent</h1><p>Point the agent at a dbt or SQL project. It scans every KPI, proves each conflict with a counterexample, drafts fixes that the engine re-checks, and opens a pull request only after you approve it.</p><Agent/></>}
