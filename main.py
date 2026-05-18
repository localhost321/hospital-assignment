from fastapi import FastAPI, UploadFile, File, HTTPException, status
import pandas as pd
import requests
import uuid
from datetime import datetime   
import json
from fastapi.responses import JSONResponse
# from fastapi.status import status


app = FastAPI()

BASE_URL = "https://hospital-directory.onrender.com/hospitals/"


async def create_hospital(payload, row_number):
        try:
            res =  requests.post(BASE_URL, json=payload)

            if res.status_code in [200, 201]:
                data = res.json()
                return {
                    "row": row_number,
                    "hospital_id": data["id"],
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
        # validate CSV file
        try:
            df = pd.read_csv(file.file)
        except Exception as e:
                    raise HTTPException(status_code=400, detail="Invalid CSV file")

        # length check
        len_df = len(df)
        if len_df>20:
            return {'message': "Maximum length of 20 records allowrd in CSV"}

        batch_id = str(uuid.uuid4())
        print("batch_id", batch_id)
        failed_hospitals, processed_hospitals = 0, 0
        start_time = datetime.now()
        hospitals=[]

        status_dict = {
        "created":"created_and_activated",
        "failed": "created_not_activated"
        }
        for i, row in df.iterrows():
            payload = {
                    "name": row["Name"],
                    "address": row["address"],
                    "creation_batch_id": batch_id
            }
            response = await create_hospital(payload, i)

            hospitals.append({
                'row':i + 1,
                "hospital_id":response['hospital_id'],
                "name": row['Name'],
                "status": status_dict[response['status']]
                        })
            
            if response['status_code'] in [200,201]:
                processed_hospitals +=1
                print(f'hospital created for row {row}')
            else:
                failed_hospitals += 1
                print(f'hospital creation failed for row {row}')

            
        
        #activate all the hospital
        activate_response = requests.patch(
        f"{BASE_URL}batch/{batch_id}/activate")

        print("activate response", activate_response)
        
        # batch activated check
        batch_activated = True if activate_response.status_code == 200 else False

        # calculate processing time
        processing_time = datetime.now()-start_time

        # response
        data = {
            "batch_id": batch_id,
            'total_hospitals': len_df,
            'processed_hospitals': processed_hospitals,
            "failed_hospitals":failed_hospitals,
            "processing_time_seconds": str(processing_time),
            "batch_activated": batch_activated,
            "hospitals": hospitals
        }
        return JSONResponse(content={'data':data}, status_code=status.HTTP_200_OK)

    except Exception as e:
         return JSONResponse(content = {'detail':str(e)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)