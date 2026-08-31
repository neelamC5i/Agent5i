"""
Financial Calculator Tool for performing financial calculations with colored logging.
"""

from typing import Dict, Any, Optional, Union
from langchain_core.tools import BaseTool
from colorama import Fore, Style

class FinancialCalculatorTool(BaseTool):
    """Tool that performs financial calculations."""

    name: str = "financial_calculator"
    description: str = (
        "A financial calculator tool for performing financial calculations."
        "Useful for when you need to perform financial calculations like EA-DSCR or loan amount."
        "Input should be a JSON object with the calculation type and required parameters."
        "Supported calculations: 'ea_dscr', 'loan_amount'"
        "Example input for EA-DSCR: '{\"calculation\": \"ea_dscr\", \"ebitda\": value, \"growth_rate\": value, \"debt_service_obligations\": value}'"
        "Example input for Loan Amount: '{\"calculation\": \"loan_amount\", \"equity_capital\": value, \"reserves\": value, \"percentage\": value}'"
    )
    
    def _calculate_ea_dscr(self, ebitda: float, growth_rate: float, debt_service_obligations: float) -> float:
        """
        Calculate Enhanced Annualized Debt Service Coverage Ratio (EA-DSCR).
        
        EA-DSCR = (ebitda x (1+g))/(debt_service_obligations)
        
        Args:
            ebitda: Earnings Before Interest, Taxes, Depreciation, and Amortization
            growth_rate: Expected growth rate (g)
            debt_service_obligations_obligations: Debt Service Obligations
            
        Returns:
            The calculated EA-DSCR value
        """
        if debt_service_obligations == 0:
            return "Error: Debt service cannot be zero (division by zero)"
        
        return (ebitda * (1 + growth_rate)) / debt_service_obligations
    
    def _calculate_loan_amount(self, equity_capital: float, reserves: float, percentage: float = 30.0) -> float:
        """
        Calculate loan amount based on Net Worth.
        
        Loan Amount = percentage% of Net Worth (Equity Capital + Reserves)
        
        Args:
            equity_capital: Equity Capital amount
            reserves: Reserves amount
            percentage: Percentage of Net Worth (default: 30%)
            
        Returns:
            The calculated loan amount
        """
        net_worth = equity_capital + reserves
        return (percentage / 100) * net_worth
    
    def _run(
        self,
        input_str: str,
    ) -> str:
        """Use the tool to perform financial calculations."""
        import json
        
        try:
            # Parse the input JSON
            params = json.loads(input_str)
            
            # Check for required 'calculation' field
            if "calculation" not in params:
                return "Error: Missing 'calculation' field in input"
            
            calculation_type = params["calculation"].lower()
            
            # Handle different calculation types
            if calculation_type == "ea_dscr":
                # Check for required parameters
                required_params = ["ebitda", "growth_rate", "debt_service_obligations"]
                for param in required_params:
                    if param not in params:
                        return f"Error: Missing required parameter '{param}' for EA-DSCR calculation"
                
                # Extract parameters
                ebitda = float(params["ebitda"])
                growth_rate = float(params["growth_rate"])
                debt_service_obligations = float(params["debt_service_obligations"])
                
                # Perform calculation
                result = self._calculate_ea_dscr(ebitda, growth_rate, debt_service_obligations)
                
                # Format and display result
                print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 50}")
                print(Fore.MAGENTA + f"EA-DSCR Calculation:")
                print(Fore.MAGENTA + f"EBITDA: {ebitda}")
                print(Fore.MAGENTA + f"Growth Rate: {growth_rate}")
                print(Fore.MAGENTA + f"Debt Service Obligations: {debt_service_obligations}")
                print(Fore.MAGENTA + f"EA-DSCR = (EBITDA × (1 + Growth Rate)) / Debt Service Obligations")
                print(Fore.MAGENTA + f"EA-DSCR = ({ebitda} × (1 + {growth_rate})) / {debt_service_obligations}")
                print(Fore.MAGENTA + f"EA-DSCR = {result}")
                print(Style.BRIGHT + Fore.CYAN + f"{'=' * 50}\n")
                
                return str(result)
            elif calculation_type == "loan_amount":
                # Check for required parameters
                required_params = ["equity_capital", "reserves"]
                for param in required_params:
                    if param not in params:
                        return f"Error: Missing required parameter '{param}' for loan amount calculation"
                
                # Extract parameters
                equity_capital = float(params["equity_capital"])
                reserves = float(params["reserves"])
                percentage = float(params.get("percentage", 30.0))  # Default to 30% if not provided
                
                # Perform calculation
                result = self._calculate_loan_amount(equity_capital, reserves, percentage)
                
                # Format and display result
                print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 50}")
                print(Fore.MAGENTA + f"Loan Amount Calculation:")
                print(Fore.MAGENTA + f"Equity Capital: {equity_capital}")
                print(Fore.MAGENTA + f"Reserves: {reserves}")
                print(Fore.MAGENTA + f"Net Worth: {equity_capital + reserves}")
                print(Fore.MAGENTA + f"Percentage: {percentage}%")
                print(Fore.MAGENTA + f"Loan Amount = {percentage}% of Net Worth (Equity Capital + Reserves)")
                print(Fore.MAGENTA + f"Loan Amount = {percentage}% of ({equity_capital} + {reserves})")
                print(Fore.MAGENTA + f"Loan Amount = {result}")
                print(Style.BRIGHT + Fore.CYAN + f"{'=' * 50}\n")
                
                return str(result)
            else:
                return f"Error: Unsupported calculation type '{calculation_type}'"
                
        except json.JSONDecodeError:
            return "Error: Invalid JSON input"
        except ValueError as e:
            return f"Error: {str(e)}"
        except Exception as e:
            return f"Error: {str(e)}"

    async def _arun(self, input_str: str):
        """Use the tool asynchronously."""
        return self._run(input_str)
