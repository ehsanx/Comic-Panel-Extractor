import { useState } from 'react'
import './App.css'

function App() {
  const [loading, setLoading] = useState(false)
  const serverIp = window.location.hostname;

  const handleFileUpload = async (event) => {
    const file = event.target.files[0]
    if (!file) return

    setLoading(true)
    const formData = new FormData()
    formData.append("file", file)

    try {
      // 1. Point to the NEW conversion address
      const response = await fetch(`http://${serverIp}:8000/api/convert`, {
        method: "POST",
        body: formData,
      })

      if (!response.ok) {
        throw new Error("Server failed to convert the file.")
      }

      // 2. Receive the raw zip file data
      const blob = await response.blob()

      // 3. Create a temporary download link and click it automatically!
      const downloadUrl = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = downloadUrl
      
      // Name the new file elegantly
      const baseName = file.name.substring(0, file.name.lastIndexOf('.')) || file.name
      link.download = `${baseName}_Mobile.cbz`
      
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(downloadUrl)

    } catch (error) {
      console.error("Error:", error)
      alert("Make sure your Python server is running and processing!")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ padding: "20px", fontFamily: "sans-serif", textAlign: "center", backgroundColor: "#1e1e1e", color: "#fff", minHeight: "100vh" }}>
      <h1>Vintage Comic Converter</h1>
      <p style={{ color: "#aaa", marginBottom: "30px" }}>
        Upload a PDF or CBZ. The AI will crop the panels and generate a mobile-optimized CBZ file for your Pixel 8 or tablet.
      </p>
      
      <div style={{ marginBottom: "20px" }}>
        <input 
          type="file" 
          accept=".cbz, .pdf" 
          onChange={handleFileUpload} 
          style={{ padding: "10px", fontSize: "16px", cursor: "pointer", color: "#fff", backgroundColor: "#333", borderRadius: "5px" }} 
        />
      </div>

      {loading && (
        <div style={{ marginTop: "40px", color: "#00ff00" }}>
          <h3>⚙️ Processing Comic...</h3>
          <p>Extracting at 300 DPI, analyzing OpenCV contours, and cropping panels.</p>
          <p><em>This may take a minute or two depending on the page count. Please wait!</em></p>
        </div>
      )}
    </div>
  )
}

export default App