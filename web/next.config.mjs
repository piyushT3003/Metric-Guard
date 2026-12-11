export default function config(phase) {
  if (phase === "phase-development-server") return {async rewrites(){return [{source:"/api/audit",destination:"http://127.0.0.1:8000/api/audit"},{source:"/api/agent",destination:"http://127.0.0.1:8000/api/agent"}]}};
  return {output:"export",trailingSlash:true,experimental:{cpus:1,webpackBuildWorker:false},cleanDistDir:false,webpack(config){config.parallelism=1;return config}};
}

