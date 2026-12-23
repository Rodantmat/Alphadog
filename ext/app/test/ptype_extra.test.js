import { describe, it, expect } from "vitest";
import { ptypeOf } from "../src/ptype.js";
import { extraType } from "../src/ptype_extra.js";

const f = (name, category = null, cum = false) => extraType({ name, category, cum }, ptypeOf({ name, category }))?.family ?? null;
describe("second-pass families", () => {
  it("pharmacy", () => {
    expect(f("Atorvastatina Laproff Tabletas Recubiertas 20 Mg Caja X 50 U", "")).toBe("medicamento");
    expect(f("Activiral 200mg (aciclovir) 20 tabletas", "1 RX MEDICAMENTOS")).toBe("medicamento");
    expect(f("BUSCAPINA SKU11729", null, true)).toBe("medicamento");
    expect(f("Glucosamina 500 mg 60 capsulas")).toBe("suplemento");
  });
  it("non-food and leaves", () => {
    expect(f("JEANS 40077 FOR BABY", "ROPA Y ACCESORIOS")).toBe("ropa");
    expect(f("Jeringa Insulina X10 Ml 27G", "Agujas médicas")).toBe("dispositivo_medico");
    expect(f("Coche Paseador Us092 COSCO", "PASEAR")).toBe("bebe_accesorio");
  });
  it("weak signals stay empty", () => { expect(f("greatstar")).toBeNull(); expect(f("mccarthy")).toBeNull(); });
});
