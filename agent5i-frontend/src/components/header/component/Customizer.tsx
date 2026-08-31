import { Button } from "@/components/ui/button";
import { useTheme } from "next-themes";

function Customizer({setThemePopover}:any) {
  const { themes, setTheme, theme: currentTheme } = useTheme();

  return (
    <div>
      <div className="p-2 space-y-6 w-600 mx-auto">
        <div>
          <label className="text-md font-semibold mb-2 block">Theme</label>
          <div className="grid grid-cols-3 gap-3">
            {themes.map((theme, index) => (
              <Button
                variant="ghost"
                key={index}
                className={`flex items-center justify-center p-2 border rounded-lg text-sm font-medium 
                  ${
                    currentTheme === theme
                      ? " border-black border-2 shadow-lg"
                      : "bg-white text-black border-gray-300 hover:shadow-sm"
                  }`}
                onClick={() => {setTheme(theme); setThemePopover(false)}}
              >
                <span
                  className={`w-4 h-4 mr-2 rounded-full ${
                    theme === "red"
                      ? "bg-red-500"
                      : theme === "system"
                      ? "bg-blue-800"
                      : theme === "green"
                      ? "bg-green-500"
                      : theme === "orange"
                      ? "bg-orange-500"
                      : theme === "slate"
                      ? "bg-slate-900"
                      : "bg-gray-500"
                  }`}
                ></span>
                {theme}
              </Button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
export default Customizer;
