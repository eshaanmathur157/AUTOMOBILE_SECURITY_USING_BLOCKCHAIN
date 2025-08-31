from web3 import Web3
import json
import requests
from eth_account.messages import encode_defunct

class BadClient:
    def __init__(self):
        # Connect to local Geth node
        self.w3 = Web3(Web3.HTTPProvider('http://localhost:8545'))
        
        # Load accounts to steal client1's private key
        with open('accounts.json', 'r') as f:
            accounts = json.load(f)
            
        # Use client1's credentials but try to access client2's endpoint
        self.address = accounts['client1']['address']
        self.private_key = accounts['client1']['private_key']
        self.target_endpoint = '/mercedes/telemetry/client2_data'  # Try to access client2's data!
        
        # Load contract
        with open('contract.json', 'r') as f:
            contract_data = json.load(f)
            
        self.contract = self.w3.eth.contract(
            address=contract_data['address'],
            abi=contract_data['abi']
        )
        
    def attempt_unauthorized_access(self):
        """Attempt to access client2's data using client1's credentials"""
        try:
            print("\nBAD CLIENT: Attempting unauthorized access...")
            print(f"Using client1's address: {self.address}")
            print(f"Trying to access: {self.target_endpoint}")
            
            # Step 1: Get nonce from resource server
            print("\nGetting nonce...")
            response = requests.get('http://localhost:5000/get-nonce')
            if response.status_code != 200:
                print(f"Error getting nonce: {response.text}")
                return None
                
            nonce = response.json()['nonce']
            print(f"Received nonce: {nonce}")
            
            # Step 2: Sign the nonce with client1's private key
            print("\nSigning nonce with client1's private key...")
            message_hash = self.w3.solidity_keccak(['string'], [nonce])
            eth_message = encode_defunct(primitive=message_hash)
            signed_message = self.w3.eth.account.sign_message(
                eth_message,
                private_key=self.private_key
            )
            signature = signed_message.signature.hex()
            
            # Step 3: Try to access client2's endpoint
            print(f"\nAttempting to access client2's endpoint: {self.target_endpoint}")
            headers = {
                'X-Nonce': nonce,
                'X-Signature': signature
            }
            
            response = requests.get(
                f'http://localhost:5000{self.target_endpoint}',
                headers=headers
            )
            
            if response.status_code == 200:
                print("\nWARNING: Successfully accessed unauthorized data!")
                print(json.dumps(response.json(), indent=2))
                return response.json()
            else:
                print(f"\nAccess denied (as expected): {response.json().get('error', 'Unknown error')}")
                return None
                
        except Exception as e:
            print(f"\nError: {str(e)}")
            return None

def main():
    # Create bad client instance
    bad_client = BadClient()
    
    # Attempt unauthorized access
    bad_client.attempt_unauthorized_access()

if __name__ == "__main__":
    main()
