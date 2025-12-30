# FIA Formula 1 Document Extraction Schemas

This document provides detailed extraction schemas for all FIA Formula 1 document types, designed for automated data extraction from official FIA PDFs.

---

## Base Schemas

### DocumentHeader
Common header found in all FIA documents.

```typescript
interface DocumentHeader {
  event_name: string;           // e.g., "FORMULA 1 GRAND PRIX DE MONACO 2023"
  event_location: string;       // e.g., "Monaco"
  event_dates: string;          // e.g., "26 - 28 May 2023"
  document_number: number;      // e.g., 1, 2, 3... (sequential per event)
  from: string;                 // Issuer - "The Stewards", "FIA Formula One Race Director", etc.
  to: string;                   // Recipient - "All Teams", "All Competitors", etc.
  date: string;                 // ISO date format: "YYYY-MM-DD"
  time: string;                 // 24h format: "HH:MM"
  title: string;                // Document title
}
```

### Signature
Signature block for officials.

```typescript
interface Signature {
  name: string;                 // Full name of signatory
  role: string;                 // e.g., "Chairman of the Stewards", "FIA Technical Delegate"
  title?: string;               // Optional title/honorific
}
```

---

## 1. Entry List Schema

```typescript
interface EntryList {
  header: DocumentHeader;
  entries: EntryListItem[];
  total_entries: number;
  signatures: Signature[];
}

interface EntryListItem {
  car_number: number;           // 1-99
  driver_name: string;          // Full name
  driver_nationality: string;   // 3-letter country code (e.g., "NED", "GBR")
  team_name: string;            // Official team name
  constructor: string;          // Constructor name for championship
  chassis: string;              // Chassis model (e.g., "RB19")
  engine: string;               // Engine manufacturer (e.g., "Honda RBPT")
}
```

---

## 2. Session Classification Schemas

### Practice Classification (P1, P2, P3)

```typescript
interface PracticeClassification {
  header: DocumentHeader;
  session: "P1" | "P2" | "P3";
  weather: WeatherConditions;
  track_conditions: "Dry" | "Wet" | "Damp";
  results: PracticeResult[];
  not_classified: NotClassifiedEntry[];
  signatures: Signature[];
}

interface PracticeResult {
  position: number;
  car_number: number;
  driver_name: string;
  team: string;
  best_lap_time: string;        // Format: "M:SS.sss" or null
  gap_to_leader: string | null; // Format: "+S.sss" or null for P1
  laps_completed: number;
}

interface NotClassifiedEntry {
  car_number: number;
  driver_name: string;
  team: string;
  reason: string;               // e.g., "No time set", "Mechanical failure"
}

interface WeatherConditions {
  air_temperature: number;      // Celsius
  track_temperature: number;    // Celsius
  humidity: number;             // Percentage
  wind_speed: number;           // km/h
  wind_direction: string;       // e.g., "NW", "SE"
}
```

### Qualifying Classification

```typescript
interface QualifyingClassification {
  header: DocumentHeader;
  classification_type: "Provisional" | "Final";
  weather: WeatherConditions;
  results: QualifyingResult[];
  not_classified: NotClassifiedEntry[];
  notes?: string[];             // Any additional notes/amendments
  signatures: Signature[];
}

interface QualifyingResult {
  position: number;
  car_number: number;
  driver_name: string;
  team: string;
  q1_time: string | null;       // Format: "M:SS.sss" or null if eliminated/no time
  q2_time: string | null;
  q3_time: string | null;
  laps_completed: number;
  gap_to_pole: string | null;   // Format: "+S.sss"
}
```

### Race Classification

```typescript
interface RaceClassification {
  header: DocumentHeader;
  classification_type: "Provisional" | "Final";
  weather: WeatherConditions;
  race_distance: {
    laps: number;
    distance_km: number;
  };
  results: RaceResult[];
  not_classified: RaceNotClassified[];
  fastest_lap: {
    car_number: number;
    driver_name: string;
    lap_number: number;
    lap_time: string;
    average_speed_kph: number;
  };
  signatures: Signature[];
}

interface RaceResult {
  position: number;
  car_number: number;
  driver_name: string;
  team: string;
  laps_completed: number;
  total_time: string;           // Format: "H:MM:SS.sss" or "+Lap(s)"
  gap_to_winner: string | null; // Format: "+SS.sss" or "+N Lap(s)"
  best_lap_time: string;
  best_lap_number: number;
  average_speed_kph: number;
  points_awarded: number;       // 0-26 (including fastest lap point)
}

interface RaceNotClassified {
  car_number: number;
  driver_name: string;
  team: string;
  laps_completed: number;
  reason: "DNF" | "DNS" | "DSQ" | "Retired";
  details?: string;             // e.g., "Collision", "Engine failure"
}
```

---

## 3. Grid Schemas

### Starting Grid

```typescript
interface StartingGrid {
  header: DocumentHeader;
  grid_type: "Provisional" | "Final";
  grid_positions: GridPosition[];
  pit_lane_starts: PitLaneStart[];
  penalties_applied: GridPenalty[];
  signatures: Signature[];
}

interface GridPosition {
  position: number;
  car_number: number;
  driver_name: string;
  team: string;
  qualifying_time: string | null;
  qualifying_position: number;  // Original position before penalties
}

interface PitLaneStart {
  car_number: number;
  driver_name: string;
  team: string;
  reason: string;               // e.g., "Parc Fermé breach", "Penalty"
}

interface GridPenalty {
  car_number: number;
  driver_name: string;
  original_position: number;
  new_position: number;
  penalty_type: string;         // e.g., "3 place grid penalty", "Back of grid"
  reason: string;               // Reference to decision document
  document_reference: number;   // Document number of the decision
}
```

---

## 4. Championship Points Schema

```typescript
interface ChampionshipPoints {
  header: DocumentHeader;
  round_number: number;
  drivers_championship: DriverStanding[];
  constructors_championship: ConstructorStanding[];
  signatures: Signature[];
}

interface DriverStanding {
  position: number;
  driver_name: string;
  nationality: string;
  team: string;
  total_points: number;
  gap_to_leader?: number;
}

interface ConstructorStanding {
  position: number;
  constructor_name: string;
  total_points: number;
  gap_to_leader?: number;
}
```

---

## 5. Stewards' Decision Schemas

### Infringement Decision

```typescript
interface InfringementDecision {
  header: DocumentHeader;
  car_number: number;
  driver_name: string;
  competitor: string;           // Team name
  incident_time: string;        // Time of incident
  session: "Practice 1" | "Practice 2" | "Practice 3" | "Qualifying" | "Sprint" | "Race";
  fact: string;                 // Description of what happened
  offence: {
    description: string;
    regulations: RegulationReference[];
  };
  decision: {
    penalty_type: PenaltyType;
    penalty_details: string;
    penalty_points?: number;    // License penalty points (0-3 typically)
    total_penalty_points?: number; // Cumulative over 12 months
    fine_amount?: number;       // In EUR
    fine_currency?: "EUR";
  };
  reason: string;               // Detailed explanation
  competitors_informed: string; // e.g., "Competitors" or specific team
  right_of_appeal: boolean;
  appeal_deadline?: string;     // Time limit for appeal
  signatures: Signature[];
}

interface RegulationReference {
  regulation: string;           // e.g., "International Sporting Code"
  article: string;              // e.g., "Appendix L, Chapter IV, Article 2d"
  description?: string;
}

type PenaltyType =
  | "Time Penalty"              // 5s, 10s, etc.
  | "Grid Penalty"              // 3, 5, 10 places or back of grid
  | "Drive Through Penalty"
  | "Stop and Go Penalty"       // 5s or 10s
  | "Fine"
  | "Reprimand"                 // Driving or non-driving
  | "Disqualification"
  | "Warning"
  | "No Further Action"
  | "Drop of Grid Positions";
```

### No Further Action Decision

```typescript
interface NoFurtherActionDecision {
  header: DocumentHeader;
  car_number: number;
  driver_name: string;
  competitor: string;
  incident_time: string;
  session: string;
  fact: string;
  decision: "No Further Action";
  reason: string;
  signatures: Signature[];
}
```

### Pit Lane Speeding Infringement

```typescript
interface PitLaneSpeedingDecision extends InfringementDecision {
  speed_recorded: number;       // km/h
  speed_limit: number;          // km/h (typically 60 or 80)
  speed_excess: number;         // km/h over limit
  fine_calculation: {
    base_fine: number;
    per_kph_over: number;
    total_fine: number;
  };
}
```

---

## 6. Summons Schema

```typescript
interface Summons {
  header: DocumentHeader;
  car_number: number;
  driver_name: string;
  competitor: string;
  persons_required: SummonedPerson[];
  alleged_offence: {
    description: string;
    session: string;
    time_of_incident?: string;
    regulations?: RegulationReference[];
  };
  hearing_time: string;         // When to report
  hearing_location: string;     // e.g., "Stewards' Office"
  attachments?: string[];       // e.g., "Video", "Telemetry"
  signatures: Signature[];
}

interface SummonedPerson {
  role: "Driver" | "Team Representative" | "Technical Representative";
  name?: string;                // May be unspecified
}
```

---

## 7. Technical Delegate Reports

### Scrutineering Report

```typescript
interface ScrutineeringReport {
  header: DocumentHeader;
  session_covered: string[];    // e.g., ["P1", "P2"] or ["Race"]
  report_type: "Pre-Session" | "Post-Session" | "Self-Scrutineering";
  checks_performed: TechnicalCheck[];
  deviations_found: Deviation[];
  cars_checked: number[];       // List of car numbers
  signatures: Signature[];
}

interface TechnicalCheck {
  category: TechnicalCheckCategory;
  item: string;
  status: "Pass" | "Fail" | "N/A";
  details?: string;
}

type TechnicalCheckCategory =
  | "Tyres"
  | "Engine"
  | "Fuel System"
  | "ERS"
  | "Bodywork"
  | "Weight"
  | "Plank"
  | "Software"
  | "Safety Equipment";

interface Deviation {
  car_number: number;
  check_item: string;
  deviation_type: string;
  action_taken: string;
}
```

### Self-Scrutineering Declaration

```typescript
interface SelfScrutineeringDeclaration {
  header: DocumentHeader;
  declarations: TeamDeclaration[];
  non_submissions: {
    car_number: number;
    team: string;
    reason?: string;
  }[];
  signatures: Signature[];
}

interface TeamDeclaration {
  car_number: number;
  team: string;
  submission_time: string;
  declaration_status: "Submitted" | "Not Submitted" | "Late";
}
```

### Race Scrutineering Report

```typescript
interface RaceScrutineeringReport {
  header: DocumentHeader;
  session: "Race";
  checks_summary: {
    tyre_starting_pressures: CheckStatus;
    engine_rev_limit: CheckStatus;
    fuel_flow_meter: CheckStatus;
    instantaneous_fuel_mass_flow: CheckStatus;
    fuel_temperature: CheckStatus;
    plenum_temperature: CheckStatus;
    es_state_of_charge: CheckStatus;
    mguk_power: CheckStatus;
    mguk_speed: CheckStatus;
    mguh_speed: CheckStatus;
    custom_software_versions: CheckStatus;
    chassis_fia_checksum: CheckStatus;
    torque_control: CheckStatus;
  };
  detailed_results: DetailedScrutineeringResult[];
  signatures: Signature[];
}

type CheckStatus = "Checked - No Deviations" | "Checked - Deviations Found" | "Not Applicable";

interface DetailedScrutineeringResult {
  car_number: number;
  driver: string;
  team: string;
  all_checks_passed: boolean;
  notes?: string;
}
```

---

## 8. Power Unit (PU) Element Schemas

### New PU Elements for Competition

```typescript
interface NewPUElements {
  header: DocumentHeader;
  new_elements: PUElementChange[];
  signatures: Signature[];
}

interface PUElementChange {
  car_number: number;
  driver_name: string;
  team: string;
  elements_introduced: {
    ice: boolean;               // Internal Combustion Engine
    tc: boolean;                // Turbocharger
    mguh: boolean;              // Motor Generator Unit - Heat
    mguk: boolean;              // Motor Generator Unit - Kinetic
    es: boolean;                // Energy Store
    ce: boolean;                // Control Electronics
    ex: boolean;                // Exhaust
  };
  penalties_incurred?: string;  // Grid penalty if over allocation
}
```

### PU Elements Used Per Driver

```typescript
interface PUElementsUsed {
  header: DocumentHeader;
  season_allocations: {
    ice: number;                // 4 per season
    tc: number;                 // 4 per season
    mguh: number;               // 4 per season
    mguk: number;               // 4 per season
    es: number;                 // 2 per season
    ce: number;                 // 2 per season
    ex: number;                 // 8 per season
  };
  driver_usage: DriverPUUsage[];
  signatures: Signature[];
}

interface DriverPUUsage {
  car_number: number;
  driver_name: string;
  team: string;
  elements_used: {
    ice: number;
    tc: number;
    mguh: number;
    mguk: number;
    es: number;
    ce: number;
    ex: number;
  };
  over_allocation: {
    ice: boolean;
    tc: boolean;
    mguh: boolean;
    mguk: boolean;
    es: boolean;
    ce: boolean;
    ex: boolean;
  };
}
```

---

## 9. Restricted Number Component (RNC) Schemas

### New RNCs for Competition

```typescript
interface NewRNCs {
  header: DocumentHeader;
  new_components: RNCChange[];
  signatures: Signature[];
}

interface RNCChange {
  car_number: number;
  driver_name: string;
  team: string;
  components_introduced: {
    gearbox_case: boolean;
    gearbox_internals: boolean;
    survival_cell: boolean;
  };
  event_count_gearbox: number;  // Events since last change
  penalties_incurred?: string;
}
```

### RNCs Used Per Driver

```typescript
interface RNCsUsed {
  header: DocumentHeader;
  driver_usage: DriverRNCUsage[];
  signatures: Signature[];
}

interface DriverRNCUsage {
  car_number: number;
  driver_name: string;
  team: string;
  gearbox_case: {
    total_used: number;
    current_spec: string;       // e.g., "Spec A", "Spec B"
    events_on_current: number;
  };
  gearbox_internals: {
    total_used: number;
    events_on_current: number;
  };
  survival_cell: {
    total_used: number;
    serial_number?: string;
  };
}
```

### Gearbox Assembly Outside RNC Allocation

```typescript
interface GearboxAllocationException {
  header: DocumentHeader;
  exceptions: GearboxException[];
  signatures: Signature[];
}

interface GearboxException {
  car_number: number;
  driver_name: string;
  team: string;
  exception_type: "Force Majeure" | "Accident Damage" | "Other";
  reason: string;
  components_changed: string[];
  penalty_applied: boolean;
  penalty_details?: string;
}
```

---

## 10. Parc Fermé Schema

```typescript
interface ParcFermeChanges {
  header: DocumentHeader;
  changes: ParcFermeChange[];
  no_changes_declared: number[];  // Car numbers with no changes
  signatures: Signature[];
}

interface ParcFermeChange {
  car_number: number;
  driver_name: string;
  team: string;
  changes_made: ChangeItem[];
  authorization: "Pre-Approved" | "Technical Delegate Approved" | "Steward Approved";
}

interface ChangeItem {
  category: ParcFermeCategory;
  component: string;
  change_type: "Replacement" | "Adjustment" | "Repair";
  reason: string;
  regulation_reference?: string;
}

type ParcFermeCategory =
  | "Aerodynamic Components"
  | "Suspension"
  | "Cooling"
  | "Power Unit"
  | "Gearbox"
  | "Brake System"
  | "Setup Parameters"
  | "Safety Equipment"
  | "Software";
```

---

## 11. Race Director Schemas

### Race Director's Event Notes

```typescript
interface RaceDirectorEventNotes {
  header: DocumentHeader;
  document_version: number;     // 1, 2, 3... for updates
  sections: EventNotesSection[];
  circuit_map_reference?: string;
  attachments?: string[];
  signatures: Signature[];
}

interface EventNotesSection {
  section_number: number;
  title: string;
  content: string | EventNotesSubsection[];
}

interface EventNotesSubsection {
  reference: string;            // e.g., "1.1", "2.3.4"
  description: string;
  coordinates?: TrackCoordinate[];
}

interface TrackCoordinate {
  location: string;             // e.g., "Turn 1", "Pit Entry"
  purpose: string;              // e.g., "DRS Detection", "Track Limits"
}
```

### Race Director's Note (Updates)

```typescript
interface RaceDirectorNote {
  header: DocumentHeader;
  subject: string;              // Brief topic
  content: string;              // Full text of the note
  effective_from: string;       // When change takes effect
  supersedes?: number;          // Document number being replaced
  attachments?: string[];
  signatures: Signature[];
}
```

### DRS Zones Definition

```typescript
interface DRSZones {
  zones: DRSZone[];
}

interface DRSZone {
  zone_number: number;
  detection_point: {
    location: string;
    distance_from_start: number;  // meters
  };
  activation_point: {
    location: string;
    distance_from_start: number;
  };
  end_point: {
    location: string;
    distance_from_start: number;
  };
  zone_length: number;          // meters
}
```

---

## 12. Procedural Document Schemas

### Pre-Race Procedure

```typescript
interface PreRaceProcedure {
  header: DocumentHeader;
  schedule: ProcedureItem[];
  positions: {
    drivers_parade: DriverPosition[];
    grid_anthem: GridAnthemPosition[];
  };
  signatures: Signature[];
}

interface ProcedureItem {
  time_before_race: string;     // e.g., "-45:00", "-30:00"
  activity: string;
  location?: string;
  participants?: string[];
}

interface DriverPosition {
  car_number: number;
  driver_name: string;
  position_number: number;
}

interface GridAnthemPosition {
  car_number: number;
  driver_name: string;
  row: number;
  column: number;
}
```

### Post-Race Procedure

```typescript
interface PostRaceProcedure {
  header: DocumentHeader;
  parc_ferme_procedure: ProcedureItem[];
  podium_procedure: ProcedureItem[];
  media_activities: ProcedureItem[];
  signatures: Signature[];
}
```

### Post-Qualifying Procedure

```typescript
interface PostQualifyingProcedure {
  header: DocumentHeader;
  parc_ferme_entry: ProcedureItem[];
  media_pen_activities: ProcedureItem[];
  press_conference: {
    time: string;
    location: string;
    participants: string[];     // Usually "Top 3 Qualifiers"
  };
  signatures: Signature[];
}
```

---

## 13. Curfew Schema

```typescript
interface CurfewReport {
  header: DocumentHeader;
  curfew_period: {
    start_time: string;
    end_time: string;
    date: string;
  };
  exceptions_used: CurfewException[];
  exceptions_remaining: TeamCurfewStatus[];
  signatures: Signature[];
}

interface CurfewException {
  car_number: number;
  team: string;
  exception_number: number;     // 1st, 2nd, 3rd, 4th
  reason?: string;
}

interface TeamCurfewStatus {
  team: string;
  car_numbers: number[];
  exceptions_used_total: number;
  exceptions_remaining: number; // Out of 4 per season
}
```

---

## 14. Deleted Lap Times Schema

```typescript
interface DeletedLapTimes {
  header: DocumentHeader;
  session: "Qualifying" | "Race" | "Practice";
  deletions: LapTimeDeletion[];
  track_limits_definition?: string;  // Usually "Art. 33.3"
  signatures: Signature[];
}

interface LapTimeDeletion {
  car_number: number;
  driver_name: string;
  team: string;
  lap_number: number;
  deleted_time: string;         // Format: "M:SS.sss"
  reason: LapDeletionReason;
  turn_number?: number;         // Where violation occurred
  session_segment?: "Q1" | "Q2" | "Q3";  // For qualifying
}

type LapDeletionReason =
  | "Track Limits"              // Exceeding track boundaries
  | "Yellow Flag"               // Not respecting yellow flags
  | "Red Flag"                  // Lap during red flag
  | "Chequered Flag"            // Started lap after session end
  | "Safety Car"                // Invalid during SC
  | "VSC"                       // Virtual Safety Car period
  | "Other";
```

---

## 15. Circuit Information Schema

```typescript
interface CircuitInformation {
  header: DocumentHeader;
  circuit: {
    name: string;
    location: string;
    country: string;
    length_km: number;
    race_distance_laps: number;
    race_distance_km: number;
  };
  track_map: {
    corners: CornerInfo[];
    drs_zones: DRSZones;
    pit_lane: {
      entry_location: string;
      exit_location: string;
      length_m: number;
      speed_limit_kph: number;
    };
  };
  track_limits: TrackLimitDefinition[];
  red_zones: RedZone[];
  tyre_information?: TyrePreview;
}

interface CornerInfo {
  number: number;
  name?: string;
  type: "Hairpin" | "Chicane" | "High-Speed" | "Medium-Speed" | "Low-Speed";
}

interface TrackLimitDefinition {
  location: string;
  definition: string;
  monitoring: "Permanent" | "Driver Warning" | "Lap Deletion";
}

interface RedZone {
  location: string;
  description: string;
  restrictions: string[];
}

interface TyrePreview {
  compounds_available: string[];  // e.g., ["C3", "C4", "C5"]
  expected_degradation: "Low" | "Medium" | "High";
  strategy_notes?: string;
}
```

---

## Utility Types

```typescript
// Common enumerations used across schemas

type Session =
  | "Practice 1"
  | "Practice 2"
  | "Practice 3"
  | "Qualifying"
  | "Sprint Shootout"
  | "Sprint"
  | "Race";

type DocumentIssuer =
  | "The Stewards"
  | "FIA Formula One Race Director"
  | "FIA Formula One Technical Delegate"
  | "FIA Formula One Media Delegate"
  | "FIA Formula One Sporting Delegate";

type Team =
  | "Oracle Red Bull Racing"
  | "Scuderia Ferrari"
  | "Mercedes-AMG Petronas F1 Team"
  | "McLaren F1 Team"
  | "Aston Martin Aramco Cognizant F1 Team"
  | "BWT Alpine F1 Team"
  | "Williams Racing"
  | "Scuderia AlphaTauri"
  | "Alfa Romeo F1 Team Stake"
  | "Haas F1 Team";

// Validation patterns
type LapTimeFormat = string;    // Regex: /^\d:[0-5]\d\.\d{3}$/
type TimeFormat = string;       // Regex: /^[0-2]\d:[0-5]\d$/
type DateFormat = string;       // Regex: /^\d{4}-\d{2}-\d{2}$/
```

---

## Document Type Mapping

| File Name Pattern | Schema Type |
|-------------------|-------------|
| `Entry List*` | EntryList |
| `P1 Classification*` | PracticeClassification |
| `P2 Classification*` | PracticeClassification |
| `P3 Classification*` | PracticeClassification |
| `*Qualifying Classification*` | QualifyingClassification |
| `*Race Classification*` | RaceClassification |
| `*Starting Grid*` | StartingGrid |
| `Championship Points*` | ChampionshipPoints |
| `Infringement*` | InfringementDecision |
| `Decision*` | InfringementDecision or NoFurtherActionDecision |
| `Summons*` | Summons |
| `*scrutineering*` | ScrutineeringReport |
| `Self scrutineering*` | SelfScrutineeringDeclaration |
| `New PU elements*` | NewPUElements |
| `PU elements used*` | PUElementsUsed |
| `New RNCs*` | NewRNCs |
| `RNCs used*` | RNCsUsed |
| `Gearbox*RNC*` | GearboxAllocationException |
| `*Parc Fermé*` | ParcFermeChanges |
| `Race Director's Event Notes*` | RaceDirectorEventNotes |
| `Race Director's Note*` | RaceDirectorNote |
| `Pre-Race Procedure*` | PreRaceProcedure |
| `Post-Race Procedure*` | PostRaceProcedure |
| `Post-Qualifying Procedure*` | PostQualifyingProcedure |
| `Curfew*` | CurfewReport |
| `*Deleted Lap Times*` | DeletedLapTimes |
| `*Circuit Map*` | CircuitInformation |

---

## Implementation Notes

1. **PDF Extraction Challenges:**
   - Tables may span multiple pages
   - Headers repeat on each page
   - Signatures may be images requiring OCR
   - Some documents contain embedded images (circuit maps, diagrams)

2. **Data Validation:**
   - Car numbers must be between 1-99
   - Lap times follow M:SS.sss format
   - Document numbers are sequential within an event
   - Date/time must be consistent within document

3. **Relationships:**
   - Summons documents reference subsequent Decision documents
   - Grid documents reference Classification and Decision documents
   - PU/RNC tracking documents are cumulative across the season

4. **Missing Data Handling:**
   - Use `null` for missing optional fields
   - Use empty arrays `[]` for no entries in list fields
   - Use "N/A" string for not applicable checks

---

*Schema definitions based on analysis of 2023 Monaco Grand Prix FIA documentation (57 documents)*
*Last updated: December 2024*
