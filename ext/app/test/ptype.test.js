import { describe, it, expect } from "vitest";
import { ptypeOf, ptypeKey, ptypeSqlFilter, familyTypes } from "../src/ptype.js";

const k = (name, category = null) => ptypeKey({ name, category });
describe("ptype: head noun decides, not the flavour", () => {
  it("arequipe family", () => {
    for (const n of ["Arequipe ALPINA vaso x10und 50gr (500  gr)", "Manjar blanco COLANTA x220 g", "Dulce De Leche CLAUSS 250  gr", "AREQUIPE PROLECHE 220 GR", "Salsa Arequipe Shefrut"].slice(0, 4)) expect(k(n)).toBe("arequipe");
  });
  it("arequipe as a flavour is NOT arequipe", () => {
    expect(k("Yogurt Uvas Pasas Arequipe Duo ALPINA 282 ml")).toBe("yogurt");
    expect(k("Galletas EKONO wafer arequipe (117  gr)")).toBe("galleta");
    expect(k("Chocolatina JUMBO rellena de arequipe")).toBe("chocolatina");
    expect(k("Helado SINFONIA Arequipe Alfajor (320  gr)")).toBe("helado");
    expect(k("Brownie CHOCORAMO Mini Arequipe x12und")).toBe("ponque");
    expect(k("Colada MAIZENA sabor arequipe")).toBe("colada");
    expect(k("Salsa Arequipe Shefrut 1000 g")).toBe("salsa");
  });
  it("marketing filler does not hide the head noun", () => { expect(k("Oferta yogurt COLANTA fresa")).toBe("yogurt"); expect(k("Combo Clauss Arequipe x 250 G + Obleas")).toBe("arequipe"); });
  it("other families", () => {
    expect(k("Gaseosa COLOMBIANA botella (1500 ml)")).toBe("gaseosa");
    expect(k("Shampoo Heads 2En1 Sve-Man 375 Ml")).toBe("shampoo");
    expect(k("Detergente líquido TIDE original")).toBe("detergente");
    expect(k("Crema Dental Colgate Total 75ml")).toBe("pasta_dental");
    expect(k("Whey Protein Isolate Pure Iso")).toBe("proteina");
  });
  it("pet food is a pet type whatever the protein", () => { expect(k("Paté con Pollo y Pavo para Perros")).toBe("mascota_perro"); expect(k("Royal Canin Early Renal", "Alimento Seco para Gatos")).toBe("mascota_gato"); });
  it("falls back to the category leaf, then to a leaf slug; generic leaves give null", () => {
    expect(k("Dulce NEBRASKA", "/Bebidas, snacks y dulces/Dulces y chocolates/Arequipes y obleas/")).toBe("arequipe");
    expect(k("Cuchuco CERECOL x500 g", "/Despensa/Granos/")).toBe("cat:granos");
    expect(k("Algo raro", "/Despensa/Otros/")).toBeNull();
    expect(k("Algo raro", "en:snacks")).toBeNull();
    expect(k("Algo raro", null)).toBeNull();
  });
  it("a snack is a snack whatever it is made of or tastes like", () => {
    for (const n of ["Rosquillas Integral Naturela Arroz X 36g", "Rosquitas TOSH Hornedas queso, tomate y quinua", "Achiras del Huila 150g", "Papas MARGARITA costillas caramelizadas x120 g", "Papas Monterojo Sal Rosada Himalaya X 100g", "PAPAS PRINGLES QUESO X 40 GR"]) expect(k(n), n).toBe("snack_salado");
    expect(k("Arroz Diana x 500 g")).toBe("arroz"); expect(k("Papa pastusa x kg")).not.toBe("snack_salado"); expect(k("Papas a la francesa McCain 1 kg")).toBe("congelado");
  });
  it("cooking cream is not milk, ravioli is not meat, margarine is not salt", () => {
    expect(k("Crema de leche NESTLE x90 g")).toBe("crema_leche"); expect(k("Leche entera COLANTA")).toBe("leche"); expect(k("RAVIOLI DORIA 250G CARNE")).toBe("pasta");
    expect(k("Esparcible CAMPI para mesa y cocina con sal")).toBe("mantequilla"); expect(k("Esparcible Crema Blanca de Avellanas 284g")).toBe("crema_untable");
    expect(k("Bebida Tosh Almendra Libre De azúcar X 1000g")).toBe("leche_vegetal"); expect(k("Nuez Moscada Molida Badia")).toBe("condimento"); expect(k("Crema dental Colgate")).toBe("pasta_dental");
  });
  it("sql prefilter is a superset pattern; family lists", () => {
    const { pattern } = ptypeSqlFilter(["arequipe"]); expect(new RegExp(pattern).test("arequipe alpina")).toBe(true);
    expect(familyTypes("untable_dulce")).toEqual(expect.arrayContaining(["arequipe", "crema_untable"]));
    expect(ptypeOf({ name: "Arequipe X" }).family).toBe("untable_dulce");
  });
});
