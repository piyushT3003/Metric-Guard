import {dictionary} from "../data"
import {Dictionary} from "../../components/Dictionary"
export default function Page(){return <><div className="kicker">METRIC CATALOG</div><h1>Metric dictionary</h1><p>Manage the definitions used as references during an audit.</p><Dictionary initial={dictionary()}/></>}

