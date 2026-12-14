import {dictionary} from "../data"
import {Dictionary} from "../../components/Dictionary"
export default function Page(){return <><div className="kicker">METRIC CATALOG</div><h1>Metric dictionary</h1><p>The certified definitions every audit compares against: the single source of truth for each KPI.</p><p className="hint"><b>How to use:</b> search, edit or add a metric, then press <b>Validate dictionary</b>. Changes are saved in this browser only, so you can experiment freely.</p><Dictionary initial={dictionary()}/></>}

