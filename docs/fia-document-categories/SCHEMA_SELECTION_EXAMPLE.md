# Schema Selection Example

This document demonstrates the approach for selecting appropriate extraction schemas for FIA documents using a compositional (multiple schemas per document) approach.

---

## Schema Design Philosophy

### One Schema vs Multiple Schemas Per Document

**Multiple schemas per document is the recommended approach.**

| Approach | Pros | Cons |
|----------|------|------|
| **One schema per document** | Simple 1:1 mapping, easier to understand | Redundant definitions, harder to maintain, misses shared patterns |
| **Multiple/compositional schemas** | Reusable components, reflects document structure, easier validation | Slightly more complex implementation |

FIA documents are inherently **compositional**:
- Every document has a `DocumentHeader` (event, date, time, issuer)
- Every document has `Signature[]` at the end
- The middle "content" section varies by type
- Some documents contain multiple distinct data structures (e.g., Championship Points has *both* Drivers AND Constructors tables)

**Recommended approach:** Use schema composition where a document extraction combines:
1. `DocumentHeader` (always)
2. One or more content schemas (type-specific)
3. `Signature[]` (always)

---

## Example: Summons Document

**Document:** `Summons - Car 18 - Alleged Weighbridge Procedure Infringement_20230527_1746.pdf`

**Source:** 2023 Monaco Grand Prix, Document 36

### Raw Document Content

```
2023 MONACO GRAND PRIX
26 - 28 May 2023

From        The Stewards                           Document    36
To          The Team Manager,                      Date        27 May 2023
            Aston Martin Aramco Cognizant F1 Team  Time        17:37

The driver and team representative are required to report to the Stewards at 18:30
in relation to the incident below.

No / Driver    18 - Lance Stroll

Reason         Alleged breach of Article 35.1 b) of the FIA Formula One Sporting
               Regulations – Weighbridge procedure infringement.

Tim Mayer           Felix Holter
Danny Sullivan      Jean-François Calmes

The Stewards
```

---

## Step 1: Document Classification

Looking at the filename and content, identify this as a **Summons** document based on:

| Indicator | Value |
|-----------|-------|
| Filename contains | "Summons" |
| Structure has | "No / Driver" and "Reason" fields |
| Contains | Requirement to "report to the Stewards" |
| Does NOT contain | "Decision" or "Penalty" (this is a pre-hearing notification) |

---

## Step 2: Select Schemas (Compositional)

This document requires **3 schemas**:

| Schema | Purpose |
|--------|---------|
| `DocumentHeader` | Event metadata, document number, issuer, recipient, date/time |
| `Summons` | The summons-specific content (driver, reason, hearing time) |
| `Signature[]` | The four stewards' names |

---

## Step 3: Extracted Data

### Schema 1: DocumentHeader

```typescript
const header: DocumentHeader = {
  event_name: "2023 MONACO GRAND PRIX",
  event_location: "Monaco",
  event_dates: "26 - 28 May 2023",
  document_number: 36,
  from: "The Stewards",
  to: "The Team Manager, Aston Martin Aramco Cognizant F1 Team",
  date: "2023-05-27",
  time: "17:37",
  title: "Summons - Car 18 - Alleged Weighbridge Procedure Infringement"
};
```

### Schema 2: Summons (content-specific)

```typescript
const summons: Summons = {
  car_number: 18,
  driver_name: "Lance Stroll",
  competitor: "Aston Martin Aramco Cognizant F1 Team",
  persons_required: [
    { role: "Driver" },
    { role: "Team Representative" }
  ],
  alleged_offence: {
    description: "Weighbridge procedure infringement",
    session: null,  // Not specified in this document
    regulations: [{
      regulation: "FIA Formula One Sporting Regulations",
      article: "Article 35.1 b)",
      description: "Weighbridge procedure infringement"
    }]
  },
  hearing_time: "18:30",
  hearing_location: "Stewards' Office"  // Implied standard location
};
```

### Schema 3: Signatures

```typescript
const signatures: Signature[] = [
  { name: "Tim Mayer", role: "Steward" },
  { name: "Felix Holter", role: "Steward" },
  { name: "Danny Sullivan", role: "Steward" },
  { name: "Jean-François Calmes", role: "Steward" }
];
```

---

## Step 4: Combined Document Model

```typescript
interface ExtractedDocument {
  document_type: "Summons";
  header: DocumentHeader;
  content: Summons;
  signatures: Signature[];
}

// Full extracted document
const extractedDocument: ExtractedDocument = {
  document_type: "Summons",
  header: {
    event_name: "2023 MONACO GRAND PRIX",
    event_location: "Monaco",
    event_dates: "26 - 28 May 2023",
    document_number: 36,
    from: "The Stewards",
    to: "The Team Manager, Aston Martin Aramco Cognizant F1 Team",
    date: "2023-05-27",
    time: "17:37",
    title: "Summons - Car 18 - Alleged Weighbridge Procedure Infringement"
  },
  content: {
    car_number: 18,
    driver_name: "Lance Stroll",
    competitor: "Aston Martin Aramco Cognizant F1 Team",
    persons_required: [
      { role: "Driver" },
      { role: "Team Representative" }
    ],
    alleged_offence: {
      description: "Weighbridge procedure infringement",
      session: null,
      regulations: [{
        regulation: "FIA Formula One Sporting Regulations",
        article: "Article 35.1 b)",
        description: "Weighbridge procedure infringement"
      }]
    },
    hearing_time: "18:30",
    hearing_location: "Stewards' Office"
  },
  signatures: [
    { name: "Tim Mayer", role: "Steward" },
    { name: "Felix Holter", role: "Steward" },
    { name: "Danny Sullivan", role: "Steward" },
    { name: "Jean-François Calmes", role: "Steward" }
  ]
};
```

---

## Why Multiple Schemas Works Better

### 1. Reusability
The same `DocumentHeader` schema extracts the top section of *every* FIA document - no duplication needed.

### 2. Validation
Can validate header independently from content. If header parsing fails, you know exactly where the issue is.

### 3. Relationships
This Summons (Doc 36) likely has a corresponding `InfringementDecision` document (Doc 37 or later). The shared fields link them:
- `car_number: 18`
- `driver_name: "Lance Stroll"`
- `regulations: "Article 35.1 b)"`

### 4. Flexibility
If FIA adds new fields to headers in future seasons, update the `DocumentHeader` schema once and it applies everywhere.

### 5. Query Efficiency
Can query across document types easily:
- "All documents for car 18" - query by `header.to` or `content.car_number`
- "All summons from Monaco" - query by `header.event_location` + `document_type`
- "All weighbridge infractions" - query by `content.alleged_offence.description`

---

## Schema Selection Decision Tree

```
┌─────────────────────────────────────────────────────────────┐
│                    Read Document                             │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│            Always extract: DocumentHeader                    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│    Classify by filename pattern OR document structure        │
│                                                              │
│    "Summons*"           → Summons schema                     │
│    "Infringement*"      → InfringementDecision schema        │
│    "*Classification*"   → Classification schema (P1/Q/Race)  │
│    "*Starting Grid*"    → StartingGrid schema                │
│    "New PU*"            → NewPUElements schema               │
│    etc.                                                      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│            Always extract: Signature[]                       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│         Combine into ExtractedDocument wrapper               │
└─────────────────────────────────────────────────────────────┘
```

---

*Example based on 2023 Monaco Grand Prix Document 36*
*Last updated: December 2024*
