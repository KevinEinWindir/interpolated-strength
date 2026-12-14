// lb/kg conversions. The database stores every weight in kg, and the app shows
// and takes weights in the user's unit ("imperial" = lb, "metric" = kg).
import type { User } from "@/api";

export type UnitSystem = User["unit_system"];

// Exact definition of the pound.
export const KG_PER_LB = 0.45359237;

export function unitLabel(unit: UnitSystem): string {
  return unit === "imperial" ? "lb" : "kg";
}

// What the user typed (lb or kg) to kg, rounded to 3 decimals for the database.
export function toKg(value: number, unit: UnitSystem): number {
  const kg = unit === "imperial" ? value * KG_PER_LB : value;
  return Math.round(kg * 1000) / 1000;
}

// kg to the user's unit, rounded to 1 decimal (225 lb survives the round trip).
export function fromKg(kg: number, unit: UnitSystem): number {
  const value = unit === "imperial" ? kg / KG_PER_LB : kg;
  return Math.round(value * 10) / 10;
}

// 102.058 kg shows as "225 lb" or "102.1 kg". 0 shows as "Bodyweight".
export function formatWeight(kg: number, unit: UnitSystem): string {
  if (kg === 0) return "Bodyweight";
  const value = fromKg(kg, unit);
  return `${Number.isInteger(value) ? value : value.toFixed(1)} ${unitLabel(unit)}`;
}

// The smallest step a barbell is usually loaded in.
export function plateStep(unit: UnitSystem): number {
  return unit === "imperial" ? 5 : 2.5;
}

// For estimates: kg to the user's unit, rounded to the nearest step. A 1RM uses
// step 1 ("252 lb"), a recommended weight uses the plate step ("185 lb").
export function formatToStep(kg: number, unit: UnitSystem, step: number): string {
  const value = unit === "imperial" ? kg / KG_PER_LB : kg;
  return `${Math.round(value / step) * step} ${unitLabel(unit)}`;
}

// Total volume as a whole number with commas, like "12,345 lb".
export function formatVolume(kg: number, unit: UnitSystem): string {
  const value = Math.round(unit === "imperial" ? kg / KG_PER_LB : kg);
  return `${value.toLocaleString()} ${unitLabel(unit)}`;
}
