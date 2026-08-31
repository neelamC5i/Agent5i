import React from 'react'
import { Dialog, DialogContent, DialogTitle, } from '../ui/dialog'
import DWGStepper from '@/components/agents/components/DwgStepper'

const AutocadDwgProcessingAgent = ({dwgDialog,setDwgDialog}:any) => {
  return (
    <Dialog open={dwgDialog} onOpenChange={setDwgDialog} >
    {/* <DialogTrigger>
      <Card className="p-2 shadow-lg rounded-lg border-2 border-blue-100">
        <CardHeader className="flex  p-2">
          <div className="flex justify-center">
            <div className="bg-gray-100 h-28 w-28 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
              <span className="text-3xl font-bold text-gray-700">
                {"DWG Layer Tool"?.substring(0, 2).toUpperCase()}
              </span>
            </div>
          </div>
          <div>
            <CardTitle className="py-2 text-2lg">
              <p className="text-lg ">Autocad DWG Processing Agent</p>
            </CardTitle>
            <CardDescription className=" h-16 overflow-hidden text-ellipsis line-clamp-3 text-muted-foreground">
              A tool to upload DWG files, preview and select layers, and export the processed file with custom layer modifications.
            </CardDescription>
          </div>
        </CardHeader>
      </Card> 
    </DialogTrigger> */}
    <DialogContent className="max-w-[1200px] h-[628px]">
      <DialogTitle className='text-center'>Autocad DWG Processing Agent</DialogTitle>
      <DWGStepper />
    </DialogContent>
  </Dialog>
  )
}

export default AutocadDwgProcessingAgent