import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Dataset } from "../types";
import { ClassificationBadge } from "./ClassificationBadge";
import { Findings } from "./Findings";
import { LineageStrip } from "./LineageStrip";
import { RequestForm, validate } from "./RequestForm";
import { RiskMeter, riskBand } from "./RiskMeter";

const owner = { id: 9, email: "o@x.com", name: "Owner", department: "finance", role: "data_owner" } as const;

const dailyPnl: Dataset = {
  id: 1,
  name: "daily_pnl",
  description: "",
  domain: "finance",
  classification: "internal",
  effective_classification: "confidential",
  contains_pii: false,
  owner,
  upstreams: [
    { id: 2, name: "trade_executions", classification: "confidential" },
    { id: 3, name: "market_prices", classification: "public" },
  ],
};

describe("validate", () => {
  it("requires a specific purpose", () => {
    expect(validate("need data", 30)).toHaveLength(1);
    expect(validate("Reconcile desk P&L against the general ledger", 30)).toEqual([]);
  });

  it("bounds the duration", () => {
    const purpose = "Reconcile desk P&L against the general ledger";
    expect(validate(purpose, 0)).toHaveLength(1);
    expect(validate(purpose, 366)).toHaveLength(1);
    expect(validate(purpose, 2.5)).toHaveLength(1);
  });
});

describe("RequestForm", () => {
  it("blocks submission and explains why when the purpose is vague", async () => {
    const onSubmit = vi.fn();
    render(<RequestForm dataset={dailyPnl} onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText("Business purpose"), "stuff");
    await userEvent.click(screen.getByRole("button", { name: "Submit request" }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("at least 25 characters");
  });

  it("submits a valid request with the chosen access level", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<RequestForm dataset={dailyPnl} onSubmit={onSubmit} />);
    await userEvent.click(screen.getByLabelText("Write"));
    await userEvent.type(
      screen.getByLabelText("Business purpose"),
      "  Reconcile desk P&L against the general ledger  ",
    );
    await userEvent.click(screen.getByRole("button", { name: "Submit request" }));
    expect(onSubmit).toHaveBeenCalledWith({
      dataset_id: 1,
      access_level: "write",
      purpose: "Reconcile desk P&L against the general ledger",
      duration_days: 30,
    });
  });

  it("shows server errors to the user", async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error("Owners already have access"));
    render(<RequestForm dataset={dailyPnl} onSubmit={onSubmit} />);
    await userEvent.type(
      screen.getByLabelText("Business purpose"),
      "Reconcile desk P&L against the general ledger",
    );
    await userEvent.click(screen.getByRole("button", { name: "Submit request" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Owners already have access");
  });

  it("warns that long access goes to the owner", async () => {
    render(<RequestForm dataset={dailyPnl} onSubmit={vi.fn()} />);
    const duration = screen.getByRole("spinbutton");
    await userEvent.clear(duration);
    await userEvent.type(duration, "120");
    expect(screen.getByText(/goes to the owner/)).toBeInTheDocument();
  });
});

describe("RiskMeter", () => {
  it.each([
    [0, "low"],
    [30, "low"],
    [31, "medium"],
    [60, "medium"],
    [61, "high"],
  ] as const)("maps %i to %s", (score, band) => {
    expect(riskBand(score)).toBe(band);
  });

  it("exposes the score to assistive technology", () => {
    render(<RiskMeter score={72} />);
    expect(screen.getByRole("meter")).toHaveAccessibleName("High risk, 72 out of 100");
  });
});

describe("ClassificationBadge", () => {
  it("shows only the own level when nothing is inherited", () => {
    render(<ClassificationBadge level="internal" effective="internal" />);
    expect(screen.queryByText(/inherited/)).not.toBeInTheDocument();
  });

  it("shows the inherited level when lineage raises it", () => {
    render(<ClassificationBadge level="internal" effective="restricted" />);
    expect(screen.getByText("Internal")).toBeInTheDocument();
    expect(screen.getByText(/Restricted/)).toHaveTextContent("(inherited)");
  });
});

describe("LineageStrip", () => {
  it("lists upstream sources and explains raised sensitivity", () => {
    render(<LineageStrip dataset={dailyPnl} />);
    expect(screen.getByText("trade_executions")).toBeInTheDocument();
    expect(screen.getByText("market_prices")).toBeInTheDocument();
    expect(screen.getByText(/reviewed at that level/)).toBeInTheDocument();
  });
});

describe("Findings", () => {
  it("lists blocking findings first", () => {
    render(
      <Findings
        findings={[
          { code: "CROSS_DOMAIN", severity: "info", message: "Different department" },
          { code: "PURPOSE_INSUFFICIENT", severity: "block", message: "Too vague" },
        ]}
      />,
    );
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("PURPOSE_INSUFFICIENT");
  });
});
