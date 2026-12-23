import * as echarts from "echarts";
import { useEffect, useRef } from "react";
import type { IndicatorRow } from "../lib/api";

interface Props {
  source: "glass" | "ncbi";
  rows: IndicatorRow[];
}

export function TrendChart({ source, rows }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = echarts.init(containerRef.current);
    const sorted = [...rows].sort((left, right) => left.year - right.year);
    const years = sorted.map((row) => String(row.year));
    const values = sorted.map((row) =>
      (source === "glass" ? row.resistance_prevalence : row.gene_detect_freq) ?? 0,
    );
    const counts = sorted.map((row) =>
      (source === "glass" ? row.tested_n : row.eligible_isolates) ?? 0,
    );

    chart.setOption({
      tooltip: { trigger: "axis" },
      toolbox: { feature: { saveAsImage: { title: "Export chart" } } },
      legend: { bottom: 0 },
      grid: { left: 48, right: 52, top: 28, bottom: 54 },
      xAxis: { type: "category", data: years },
      yAxis: [
        {
          type: "value",
          name: source === "glass" ? "Clinical prevalence (%)" : "Gene-hit frequency (%)",
          min: 0,
          max: 1,
          axisLabel: { formatter: (value: number) => `${Math.round(value * 100)}%` },
        },
        { type: "value", name: "Denominator (n)" },
      ],
      series: [
        {
          name: source === "glass" ? "Tested isolates (n)" : "Eligible genomes (n)",
          type: "bar",
          yAxisIndex: 1,
          data: counts,
          itemStyle: { color: "rgba(15, 107, 100, 0.20)" },
        },
        {
          name: source === "glass" ? "WHO GLASS prevalence" : "NCBI gene-hit frequency",
          type: "line",
          smooth: true,
          data: values,
          itemStyle: { color: source === "glass" ? "#0f6b64" : "#5b3cc4" },
          lineStyle: { width: 3 },
        },
      ],
    });

    const resize = () => chart.resize();
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      chart.dispose();
    };
  }, [rows, source]);

  return <div ref={containerRef} className="h-80 w-full" role="img" aria-label="AMR trend chart" />;
}
