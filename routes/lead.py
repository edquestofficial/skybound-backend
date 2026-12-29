import io
import os
import shutil
from typing import List, Optional, Any
from fastapi import APIRouter, File, Form, HTTPException,Depends, UploadFile, Body, Query
from schemas.lead import Lead, EditLead, SearchLead, Vendor
import pandas as pd
import numpy as np
from models.response import Response
from core.role import Role
from utility.auth import role_required
from services.lead import (
    addTimeLine,
    bulk_create_lead,
    count_lead,
    create_lead,
    create_lead_by_indiamart,
    delete_lead,
    deleteTimeline,
    editTimeLine,
    ensure_indiamart_lead_schema,
    fetch_lead,
    fetch_sales_calls,
    getLeadByUniqueID,
    updateLead,
)
from datetime import date, timedelta
from calendar import monthrange

lead_router = APIRouter()


@lead_router.post("/create")
def create(lead: Lead,userinfo = Depends(role_required([Role.Admin,Role.SalesHead]))):
    response  = create_lead(lead,userinfo)
    if response is not None:
        return Response(
                status=True,
                code=200,
                message="Lead created successfully",
                data=[]
            )
    else:
         return Response(
                status=False,
                code=200,
                message="Invalid data",
                data=[]
            )


@lead_router.get("/vendors")
def get_vendors(
    userinfo=Depends(role_required([Role.Admin, Role.SalesHead, Role.Sales])),
):
    return Response(
        status=True,
        code=200,
        message="Vendors fetched successfully",
        data=[vendor.value for vendor in Vendor],
    )


@lead_router.post("/")
def fetch( lead :SearchLead, userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    print("fetch lead called with:", lead)
    result = fetch_lead(lead,userinfo)
    return Response(
            status=True,
            code=200,
            message="Lead fetch successfully",
            data=result
        )

@lead_router.post("/edit")
def edit(update:EditLead, userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    
    if len(update.id) == 0:
        return Response(
            status=False,
            code=400,
            message="Please provide the atleast one lead id",
            data=[]
        )
    else:
        ids = update.id
        del update.id
        for id in ids:
            loggedin_userId = userinfo['id']
            updateLead(id,update, loggedin_userId)
    return Response(
            status=True,
            code=200,
            message="Lead update successfully",
            data=[]
                )   
   
@lead_router.get("/count")
def dashboardCount( userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    result = count_lead(userinfo)
    return Response(
            status=True,
            code=200,
            message="Fetch count successfully",
            data=result
        )

@lead_router.get("/calls")
def sales_calls(
    period: Optional[str] = Query(None),
    month: Optional[int] = Query(None, ge=1, le=12),
    week: Optional[int] = Query(None, ge=1, le=53),
    year: Optional[int] = Query(None, ge=1, le=9999),
    userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead])),
):
    if period not in (None, "monthly", "weekly"):
        raise HTTPException(
            status_code=422,
            detail="Period must be either 'monthly' or 'weekly'",
        )

    if period is None:
        if month is not None and week is None and year is not None:
            period = "monthly"
        elif week is not None and month is not None and year is not None:
            period = "weekly"
        elif month is not None or week is not None or year is not None:
            raise HTTPException(
                status_code=422,
                detail="Provide month and year, and provide week when selecting weekly data",
            )

    start_date = None
    end_date = None
    if period == "monthly":
        if month is None or year is None or week is not None:
            raise HTTPException(
                status_code=422,
                detail="Monthly filtering requires month and year only",
            )
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])
    elif period == "weekly":
        if week is None or year is None or month is None:
            raise HTTPException(
                status_code=422,
                detail="Weekly filtering requires month, year, and week",
            )
        month_start = date(year, month, 1)
        month_end = date(year, month, monthrange(year, month)[1])
        try:
            selected_week_start = date.fromisocalendar(year, week, 1)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Year {year} has no ISO week {week}",
            )
        selected_week_end = selected_week_start + timedelta(days=6)
        start_date = max(month_start, selected_week_start)
        end_date = min(month_end, selected_week_end)
        if start_date > end_date:
            raise HTTPException(
                status_code=422,
                detail=f"ISO week {week} of {year} does not overlap month {month}",
            )

    result = fetch_sales_calls(userinfo, start_date, end_date)
    return Response(
        status=True,
        code=200,
        message="Sales calls fetched successfully",
        data=result,
    )

@lead_router.post("/timeline")
def create( id: int = Form(...),
    comment: Optional[str] = Form(None),
    files: Optional[List[UploadFile]] = File(None),userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    saved_files = []
    docs :str = ""
    if files:
        upload_dir = "Lead_Doc"
        os.makedirs(upload_dir, exist_ok=True)

        for file in files:
            file_location = f"{upload_dir}/{id}_{file.filename}"
            with open(file_location, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            saved_files.append(file_location)
        docs = ",".join(saved_files)
    if files  or comment :
        addTimeLine(id, comment, userinfo, docs)
    return Response(
            status=True,
            code=200,
            message="Comment added successfully",
            data=[]
        )
@lead_router.post("/timelineEdit")
def edit_timeline(id: int = Form(...), docs_urls :Optional[str] = Form(None), comment: Optional[str] = Form(None),
    files: Optional[List[UploadFile]] = File(None),userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    saved_files = []
    if files:
        upload_dir = "Lead_Doc"
        os.makedirs(upload_dir, exist_ok=True)
        if docs_urls and docs_urls[-1] != ",":
            docs_urls += ","
        else:            
            docs_urls = ""
        for file in files:
            file_location = f"{upload_dir}/{id}_{file.filename}"
            with open(file_location, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            saved_files.append(file_location)
        docs_urls += ",".join(saved_files)
    
    if files  or comment :
        editTimeLine(id, comment, userinfo, docs_urls)
    return Response(
            status=True,
            code=200,
            message="Comment edited successfully",
            data=[]
        )
@lead_router.get("/timelineDelete")
def delete_timeline(id: int, userinfo = Depends(role_required([Role.Admin, Role.Sales, Role.SalesHead]))):
    result = deleteTimeline(id, userinfo)
    if result:
        return Response(
            status=True,
            code=200,
            message="Timeline deleted successfully",
            data=[]
        )
    else:
        return Response(
            status=False,
            code=400,
            message="Failed to delete timeline",
            data=[]
        )

EXPECTED_HEADERS = [
    "s no.", "date", "name", "company name", "city", "state", "contact 1",
    "inquiry type", "e mail", "requirements", "status", "skybound person",
    "cold/hot/warm", "open/closed", "next follow up"
]
@lead_router.post("/bulkupload")
async def bulk_upload(file: UploadFile = File(...)):
    try:
        userinfo = {}
        # Read the file's content into memory
        contents = await file.read()
        buffer = io.BytesIO(contents)
        df = pd.read_excel(buffer)

        # --- 1. Header Validation ---
        header_map = {
            col: str(col).strip().lower() for col in df.columns
        }
        
        # Get a set of the standardized headers from the file
        standardized_file_headers = set(header_map.values())
        required_set = set(EXPECTED_HEADERS)

        # Check if all required headers are present in the file
        if not required_set.issubset(standardized_file_headers):
            missing_headers = list(required_set - standardized_file_headers)
            return Response(
                status=False,
                code=400,
                message="Invalid file format. missing required headers.",
                error=missing_headers
            )
# --- 2. Data Processing (ALL FIXES APPLIED) ---        
        # Rename the DataFrame columns to your standardized lowercase names
        df = df.rename(columns=header_map)
        
        # --- FIX 1: Handle NaN, empty strings, and single spaces ---
        # This replaces all of them with None, which becomes NULL in MySQL
        df = df.replace({np.nan: None, '': None, ' ': None})
        
        # --- FIX 2: Handle bad DATE columns ---
        # 'errors=coerce' turns any bad date (like 'pending') into 'NaT'
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df['next follow up'] = pd.to_datetime(df['next follow up'], errors='coerce')
        
        # --- FIX 3: Handle bad NUMBER columns ---
        # This fixes errors like "Incorrect integer value: ' ' for column 's no.'"
        # It turns any bad number (like 'N/A' or text) into 'NaN' (Not a Number)
        df['s no.'] = pd.to_numeric(df['s no.'], errors='coerce')
        
        # --- FIX 4: Convert all 'NaT' and 'NaN' into None ---
        
        df = df.replace({pd.NaT: None, np.nan: None})        
        # Convert the DataFrame to a list of dictionaries
        data_rows = df.to_dict(orient="records")
        if not bulk_create_lead(data_rows, userinfo):
            return Response(
                status=False,
                code=500,
                message="Failed to create leads from the uploaded file.",
                error="Bulk lead creation failed.",
            )
        return Response(
            status=True,
            code=200,
            message="Excel file processed and leads created successfully.",
            error=None
        )
    except Exception as e:
        return Response(
            status=False,
            code=500,
            message="An error occurred while processing the file.",
            error=str(e)
        )

@lead_router.get("/delete")
def lead_delete(lead_id: str, userinfo = Depends(role_required([Role.Admin])) ):

    delete_lead(lead_id)
    return Response(
            status=True,
            code=200,
            message=f"Lead with ID {lead_id} deleted successfully.",
            data=[]
        )
# callback function to get lead from indiamart api and create lead in skybound
@lead_router.post("/indiamart/callback")
def indiamart_callback(payload: Any = Body(...)):
    try:      
        ensure_indiamart_lead_schema()
        # Parse the IndiaMART API response
        if isinstance(payload, dict):
            response_data = payload.get("RESPONSE", {})
        else:
            response_data = payload.dict().get("RESPONSE", {}) if hasattr(payload, 'dict') else {} 
        # Map IndiaMART fields to Lead schema
        lead_data = {
            "name": response_data.get("SENDER_NAME", ""),
            "company_name": response_data.get("SENDER_COMPANY", ""),
            "city": response_data.get("SENDER_CITY", ""),
            "state": response_data.get("SENDER_STATE", ""),
            "contact_number": response_data.get("SENDER_MOBILE", "").replace("+91-", "").replace("+91", ""),
            "email": response_data.get("SENDER_EMAIL"),
            "enquiry_type": "Product Inquiry",
            "requirement": response_data.get("QUERY_MESSAGE", ""),
            "vendor": Vendor.INDIAMART.value,
        }
        indiamart_id = response_data.get("UNIQUE_QUERY_ID", "")  
       
        #get lead by indiamart_id
        duplicate_lead = getLeadByUniqueID(indiamart_id)
        if duplicate_lead and len(duplicate_lead)>0:
            print(f"Lead already exists for the lead {indiamart_id}, skipping creation.")
            return Response(
                status=False,
                code=200,
                message="Lead already exists for the given indiamart_id",
                data=[]
            )
        
        lead = Lead(**lead_data)
        response = create_lead_by_indiamart(lead, indiamart_id)
        
        if response is not None:
            return Response(
                status=True,
                code=200,
                message="Lead created successfully from indiamart",
                data=[]
            )
        else:
            return Response(
                status=False,
                code=200,
                message="Invalid data",
                data=[]
            )
    except Exception as e:
        print(f"Error processing IndiaMART callback: {str(e)}")
        print(f"Payload received: {payload}")
        return Response(
            status=False,
            code=200,
            message="Error processing IndiaMART callback",
            data=[]
        )
# @lead_router.get("/addcolumn")
# def add_column(userinfo = Depends(role_required([Role.Admin]))):
#     result = addColumn()
#     return Response(
#             status=True,
#             code=200,
#             message="Column added successfully",
#             data=[]
#         )
