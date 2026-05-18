from fastapi import FastAPI, UploadFile, File, HTTPException, status
import pandas as pd
import httpx
import asyncio
import uuid
from datetime import datetime 
from fastapi.responses import JSONResponse

app = FastAPI()

BASE_URL = "https://hospital-directory.onrender.com/hospitals/"

async def create_hospital(client: httpx.AsyncClient, payload: dict, row_number: int):
    try:
        res = await client.post(BASE_URL, json=payload, timeout=30.0)

        if res.status_code in [200, 201]:
            data = res.json()
            return {
                "row": row_number,
                "hospital_id": data.get("id"),
                "name": payload["name"],
                "status": "created",
                "status_code": res.status_code
            }
        else:
            return {
                "row": row_number,
                "hospital_id": None,
                "name": payload["name"],
                "status": "failed",
                "status_code": res.status_code
            }

    except Exception as e:
        return {
            "row": row_number,
            "hospital_id": None,
            "name": payload["name"],
            "status": "failed_exception",
            "error": str(e),
            "status_code": 500
        }


@app.post("/hospitals/bulk")
async def hospital_bulk_processing(file: UploadFile = File(...)):
    try:
        # Validate CSV file
        try:
            df = pd.read_csv(file.file)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid CSV file")

        # Length check
        len_df = len(df)
        if len_df > 20:
            return JSONResponse(
                content={'message': "Maximum length of 20 records allowed in CSV"}, 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        batch_id = str(uuid.uuid4())
        start_time = datetime.now()
        
        failed_hospitals = 0
        processed_hospitals = 0
        hospitals = []

        status_dict = {
            "created": "created_and_activated",
            "failed": "created_not_activated",
            "failed_exception": "created_not_activated"
        }

        # parallely calling api's
        tasks = []
        async with httpx.AsyncClient() as client:
            for i, row in df.iterrows():
                payload = {
                    "name": row["Name"],
                    "address": row["address"],
                    "creation_batch_id": batch_id
                }

                task = create_hospital(client, payload, int(i + 1))
                tasks.append(task)
            
            # gathering all task together
            results = await asyncio.gather(*tasks)
            
            
            for res_data in results:
                hospitals.append({
                    'row': res_data['row'],
                    "hospital_id": res_data['hospital_id'],
                    "name": res_data['name'],
                    "status": status_dict.get(res_data['status'], "created_not_activated")
                })
                
                if res_data['status_code'] in [200, 201]:
                    processed_hospitals += 1
                else:
                    failed_hospitals += 1

            # activating all hospitals by batch_id
            activate_url = f"{BASE_URL}batch/{batch_id}/activate"
            activate_response = await client.patch(activate_url, timeout=30.0)

        # Batch activated check
        batch_activated = True if activate_response.status_code == 200 else False

        # Calculate processing time
        processing_time = (datetime.now() - start_time).total_seconds()

        # Response payload
        data = {
            "batch_id": batch_id,
            'total_hospitals': len_df,
            'processed_hospitals': processed_hospitals,
            "failed_hospitals": failed_hospitals,
            "processing_time_seconds": processing_time,
            "batch_activated": batch_activated,
            "hospitals": hospitals
        }
        return JSONResponse(content={'data': data}, status_code=status.HTTP_200_OK)

    except Exception as e:
         return JSONResponse(content={'detail': str(e)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)