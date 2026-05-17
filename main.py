from fastapi import FastAPI, UploadFile, File, HTTPException
import pandas as pd
import requests
import uuid
from datetime import datetime   
import json


app = FastAPI()


@app.post("/hospitals/bulk")
async def process_with_pandas(file: UploadFile = File(...)):
    # read_csv can handle the underlying file object directly
    print("herer")
    try:
        df = pd.read_csv(file.file)
    except Exception as e:
                raise HTTPException(status_code=400, detail="Invalid CSV file")

    len_df = len(df)
    if len_df>20:
        return {'message': "Maximum length of 20 records allowrd in CSV"}

    # Example: Calculate a summary or clean data
    batch_id = uuid.uuid4()
    print("batch_id", batch_id)
    failed_hospitals,processed_hospitals = 0, 0
    start_time = datetime.now()
    hospitals=[]
    for i, row in df.iterrows():
        response = requests.post(
            "https://hospital-directory.onrender.com/hospitals/",
            json={
                "name": row["Name"],
                "address": row["address"],
                "creation_batch_id": str(batch_id)
            }
        )
        # import pdb;pdb.set_trace()
        print("response_id", json.loads(response.content))
        
        hospitals.append({
            'row':i + 1,
            "hospital_id":json.loads(response.content)['id'],
            "name": row['Name']
                    })
        
        if response.status_code ==200:
            processed_hospitals +=1
            print(f'hospital not created for row {row}')
        else:
            failed_hospitals += 1
        
    
    #activate all the hospital
    activate_response = requests.patch(
    f"https://hospital-directory.onrender.com/hospitals/batch/{batch_id}/activate")

    print("activateresponse", activate_response)
    
    batch_activated = True
    status = "created_and_activated"

    if activate_response.status_code!=200:
        batch_activated=False
        status = "created_not_activated"
        print("not actiavted")
    
    # added status
    for i in hospitals:
        i['status'] = status

    
    processing_time = datetime.now()-start_time
    data = {
        "batch_id": batch_id,
        'total_hospitals': len_df,
        'processed_hospitals': processed_hospitals,
        "failed_hospitals":failed_hospitals,
        "processing_time_seconds": processing_time,
        "batch_activated": batch_activated,
        "hospitals": hospitals
    }
    return data