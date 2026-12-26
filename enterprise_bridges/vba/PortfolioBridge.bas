Attribute VB_Name = "PortfolioBridge"
Option Explicit

Public Sub ReconcileClientFromCoreAPI()
    On Error GoTo ErrHandler
    Dim clientId As String, req As Object, body As String, ws As Worksheet
    clientId = CStr(ActiveSheet.Range("B2").Value)
    Set req = CreateObject("WinHttp.WinHttpRequest.5.1")
    req.Open "POST", "http://127.0.0.1:8000/api/reconcile/" & clientId, False
    req.SetRequestHeader "Content-Type", "application/json"
    req.Send "{}"
    If req.Status <> 200 Then Err.Raise vbObjectError + 1, , "The service returned " & req.Status
    body = req.ResponseText
    Set ws = ActiveSheet
    If InStr(body, """is_reconciled"":true") > 0 Then
        ws.Range("B4").Value = "Reconciled"
    Else
        ws.Range("B4").Value = "Unreconciled difference. Do not report figures"
    End If
    On Error Resume Next
    Dim audit As Worksheet
    Set audit = ThisWorkbook.Worksheets("AuditLog")
    If audit Is Nothing Then Set audit = ThisWorkbook.Worksheets.Add: audit.Name = "AuditLog"
    audit.Cells(audit.Rows.Count, 1).End(xlUp).Offset(1).Value = Now & " | " & clientId & " | " & body
    Exit Sub
ErrHandler:
    MsgBox "Reconciliation failed: " & Err.Description, vbExclamation
End Sub
