import { describe, expect, it } from "vitest";
import { countryOptions, guessCountry, searchLinks } from "./locale";

describe("locale", () => {
  it("guesses the country without asking", () => {
    expect(guessCountry(["en-US"], "Europe/Istanbul")).toBe("TR");
    expect(guessCountry(["pt-BR", "en-US"], "America/Sao_Paulo")).toBe("BR");
    expect(guessCountry(["en"], "UTC")).toBe("US");
  });
  it("points searches at the chosen country", () => {
    expect(searchLinks("AI Engineer", "GB")).toEqual({ linkedin: "https://www.linkedin.com/jobs/search/?keywords=AI%20Engineer&location=United%20Kingdom", indeed: "https://uk.indeed.com/jobs?q=AI%20Engineer" });
    expect(searchLinks("x", "GE").indeed).toBe("https://www.indeed.com/jobs?q=x");
    expect(countryOptions("en").find((c) => c.code === "DE")?.name).toBe("Germany");
  });
});
