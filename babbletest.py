# Nothing in this example is encrypted 
# but if the values were encrypted the underlying data would be Obfuscated. 
#
# items from BlockWithRestrictedEncryptedAttributes require a decryption key to view which 
# is stored in the PropertiesKeyChain 
#
# without the decryption key from the PropertiesKeyChain the data is unreadable
# 
# Elements contained in BlockWithRestrictedEncryptedAttributes only reveal the 
# Hash Value of the needed decryption key and none of the elements of the encrypted data block
# 
# The decryption of the elements contained in BlockWithRestrictedEncryptedAttributes 
# reveal a json dictionary of elements only when key is in the keychain 
# without the key no element information is revealed 
#  
# The contents of BlockWithRestrictedEncryptedAttributes can be padded with invalid keys and random data
# to prevent block and element count information leakage 
#

BlockWithRestrictedEncryptedAttributes = {
    '0xabc-HairColor' : 'HairColor=Blonde', 
    'InvalidElement1' : 'augue neque gravida in fermentum et sollicitudin ac orci phasellus egestas tellus', 
    'InvalidElement2' : 'scelerisque fermentum dui faucibus in ornare quam viverra orci sagittis eu volutpat', 
    'InvalidElement3' : 'sagittis eu volutpat odio facilisis mauris sit amet massa vitae tortor condimentum', 
    '0xabc-Age' : 'Age=51', 
    'InvalidElement4' : 'hendrerit gravida rutrum quisque non tellus orci ac auctor augue mauris augue',    
    '0xabc-State' : 'State=NH', 
   'InvalidElement5' : 'molestie nunc non blandit massa enim nec dui nunc mattis enim ut', 
   'InvalidElement6' : 'tellus integer feugiat scelerisque varius morbi enim nunc faucibus a pellentesque sit', 
   'InvalidElement7' : 'ut consequat semper viverra nam libero justo laoreet sit amet cursus sit', 
    '0xabc-Gender' : 'Gener=SISMALE', 
    '0xabc-Profession' : 'Profession=Executive',
   'InvalidElement8' : 'ut consequat semper viverra nam libero justo laoreet sit amet cursus sit', 
   'InvalidElement9' : 'senectus et netus et malesuada fames ac turpis egestas sed tempus urna', 
   '0xabc-Company' : 'Company=Executive',
   'InvalidElement9' : 'sit amet porttitor eget dolor morbi non arcu risus quis varius quam', 
}


PropertiesKeyChain = {
     '0xabc-Age' : '0xabc-Age-Key',
     '0xabc-Gender' : '0xabc-Gener-Key', 
}

def DecrytpWithPrivateKey(BlockWithRestrictedEncryptedAttributes, PropertiesKeyChain, PublicKey): 
    return BlockWithRestrictedEncryptedAttributes[PublicKey]
    
ReadableKeys = [] 

for Attribute in BlockWithRestrictedEncryptedAttributes.keys(): 
    if Attribute in PropertiesKeyChain.keys(): 
        ReadableKeys.append(Attribute) 

print ("ReadableKeys")        
print (ReadableKeys)        

for item in ReadableKeys: 
    print (item)
    print (DecrytpWithPrivateKey(BlockWithRestrictedEncryptedAttributes, PropertiesKeyChain, item))



    