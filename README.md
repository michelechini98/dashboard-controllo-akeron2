# Akeron PM Control Center

Cruscotto locale per monitorare commesse, risorse, capacity, Gantt operativo e forecast di carico a partire dagli export CSV dell'ERP.

## Avvio rapido

```bash
python3 -m uvicorn app.main:app --reload --port 8000
```

Poi apri:

```text
http://127.0.0.1:8000
```

Di default l'app legge i CSV da `~/Desktop`. Per usare una cartella diversa:

```bash
AKERON_DATA_DIR=/percorso/export python3 -m uvicorn app.main:app --reload --port 8000
```

## File dati attesi

L'app usa automaticamente i file disponibili tra:

- `ProjectTime.csv`
- `HResourceHours.csv`
- `HRFuturePlanner.csv`
- `HRAppointment.csv`
- `HRAbsence.csv`
- `ProjectPhaseHR.csv`
- `Project.csv`
- `ProjectMilestone.csv`
- `ProjectSale.csv`
- `ProjectPassiveInstalment.csv`
- `ProjectOverheadsCost.csv`
- `ProjectOtherCost.csv`
- `HResource.csv`
- `InternalUser.csv`
- `Customer.csv`
- `HRRole.csv`
- `BusinessUnit.csv`
- `Calendar.csv`

## Note

Alcuni export ERP contengono descrizioni libere con `;` o newline non quotati. Il loader legge in modo robusto i campi strutturati necessari al modello e ignora le parti descrittive instabili quando serve.
