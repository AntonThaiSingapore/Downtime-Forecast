export const machineSections = ["investigation", "forecasts", "explainability"] as const
type MachineSection = typeof machineSections[number]

export function isMachineSection(value: string): value is MachineSection {
  return machineSections.some(section => section === value)
}
