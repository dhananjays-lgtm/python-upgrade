import mysql.connector
from datetime import datetime

# ============================================
# DATABASE CREDENTIALS - EDIT THESE
# ============================================
DB_CONFIG = {
    'host': 'myone50.ccv20hvxnxqi.ap-south-1.rds.amazonaws.com',        # e.g., 'localhost' or '127.0.0.1'
    'user': 'myOne50',        # e.g., 'root'
    'password': 'myOne5029%*%',    # your database password
    'database': 'myOne50'     # your database name
}

# ============================================
# COLLEGE IDs - EDIT THIS LIST
# ============================================
COLLEGE_IDS = ['APTSCLG79595947',
'APTSCLG46845203',
'APTSCLG02327748',
'APTSCLG47333644',
'APTSCLG91753820',
'APTSCLG75902721',
'APTSCLG08692489',
'APTSCLG01981323',
'APTSCLG42806900',
'APTSCLG61867699',
'APTSCLG93210501',
'APTSCLG45045263',
'APTSCLG19806842',
'APTSCLG59118831',
'APTSCLG90251122',
'APTSCLG85200455',
'APTSCLG69740441',
'APTSCLG95918553',
'APTSCLG20702007',
'APTSCLG28428275',
'APTSCLG33500150',
'APTSCLG40308499',
'APTSCLG66381859',
'APTSCLG73994072',
'APTSCLG91438167',
'APTSCLG74368903',
'APTSCLG34006466',
'APTSCLG11448217',
'APTSCLG23175704',
'APTSCLG15478030',
'APTSCLG38288039',
'APTSCLG05214959',
'APTSCLG72853953',
'APTSCLG74948064',
'APTSCLG41464039',
'APTSCLG10878391',
'APTSCLG73492920',
'APTSCLG85363251',
'APTSCLG91538473',
'APTSCLG10217599',
'APTSCLG54190867',
'APTSCLG76440637',
'APTSCLG31088214',
'APTSCLG18791981',
'APTSCLG09966356',
'APTSCLG26488591',
'APTSCLG57113046',
'APTSCLG71798660',
'APTSCLG75768811',
'APTSCLG17431252',
'APTSCLG20515079',
'APTSCLG27089195',
'APTSCLG75249934',
'APTSCLG93739465',
'APTSCLG42953927',
'APTSCLG30664451',
'APTSCLG13837535',
'APTSCLG99612447',
'APTSCLG51955823',
'APTSCLG54673823',
'APTSCLG15919078',
'APTSCLG08072009',
'APTSCLG26541197',
'APTSCLG65023275',
'APTSCLG68377444',
'APTSCLG62558412',
'APTSCLG63240037',
'APTSCLG09276904',
'APTSCLG86032564',
'APTSCLG69488197',
'APTSCLG82022398',
'APTSCLG12758514',
'APTSCLG44445065',
'APTSCLG33686852',
'APTSCLG20434157',
'APTSCLG55633225',
'APTSCLG72878324',
'APTSCLG14104316',
'APTSCLG71728930',
'APTSCLG28632821',
'APTSCLG24372346',
'APTSCLG93983689',
'APTSCLG19956779',
'APTSCLG61453015',
'APTSCLG26464522',
'APTSCLG09375148',
'APTSCLG09863790',
'APTSCLG33587097',
'APTSCLG63563968',
'APTSCLG58367494',
'APTSCLG79477986',
'APTSCLG89797408',
'APTSCLG88199646',
'APTSCLG22197503',
'APTSCLG08891777',
'APTSCLG23607876',
'APTSCLG21427210',
'APTSCLG71787968',
'APTSCLG60141373',
'APTSCLG96655735',
'APTSCLG54132484',
'APTSCLG83982518',
'APTSCLG29396036',
'APTSCLG41921726',
'APTSCLG02915208',
'APTSCLG38291179',
'APTSCLG83509400',
'APTSCLG82058413',
'APTSCLG24728879',
'APTSCLG58932524',
'APTSCLG21782073',
'APTSCLG35025527',
'APTSCLG33859605',
'APTSCLG85033069',
'APTSCLG31358551',
'APTSCLG01914780',
'APTSCLG27068216',
'APTSCLG72817755',
'APTSCLG28283809',
'APTSCLG90219483',
'APTSCLG76610575',
'APTSCLG96204518',
'APTSCLG37044161',
'APTSCLG58466199',
'APTSCLG77106127',
'APTSCLG40246591',
'APTSCLG24768010',
'APTSCLG01971579',
'APTSCLG67263921',
'APTSCLG92506191',
'APTSCLG10183553',
'APTSCLG43760671',
'APTSCLG47309576',
'APTSCLG05098801',
'APTSCLG14184059',
'APTSCLG80939473',
'APTSCLG90834982',
'APTSCLG33303188',
'APTSCLG55645515',
'APTSCLG07856449',
'APTSCLG80807704',
'APTSCLG03130166',
'APTSCLG61377119',
'APTSCLG33888774',
'APTSCLG80139529',
'APTSCLG42280611',
'APTSCLG70616156',
'APTSCLG88195503',
'APTSCLG34513411',
'APTSCLG73369001',
'APTSCLG79234249',
'APTSCLG73118713',
'APTSCLG63976674',
'APTSCLG98839177',
'APTSCLG26644121',
'APTSCLG07789999',
'APTSCLG74988287',
'APTSCLG84861614',
'APTSCLG21327905',
'APTSCLG13693264',
'APTSCLG60376814',
'APTSCLG53432176',
'APTSCLG62877591',
'APTSCLG49852763',
'APTSCLG05052361',
'APTSCLG59850739',
'APTSCLG04326878',
'APTSCLG87172118',
'APTSCLG35122661',
'APTSCLG39362558',
'APTSCLG33139197',
'APTSCLG64084354',
'APTSCLG70478253',
'APTSCLG00308999',
'APTSCLG16818904',
'APTSCLG80176288',
'APTSCLG55920098',
'APTSCLG93361022',
'APTSCLG73658968',
'APTSCLG93493867',
'APTSCLG57041425',
'APTSCLG89194987',
'APTSCLG49762410',
'APTSCLG72061006',
'APTSCLG68494914',
'APTSCLG06484336',
'APTSCLG72513916',
'APTSCLG76334387',
'APTSCLG75873008',
'APTSCLG67793593',
'APTSCLG32759681',
'APTSCLG19859258',
'APTSCLG26968846',
'APTSCLG10898330',
'APTSCLG06047731',
'APTSCLG70065446',
'APTSCLG43405534',
'APTSCLG12090535',
'APTSCLG58487824',
'APTSCLG34164416',
'APTSCLG91829997',
'APTSCLG297356856',
'APTSCLG298391552',
'APTSCLG299510533',
'APTSCLG300809664',
'APTSCLG301240221',
'APTSCLG302908073',
'APTSCLG303516169',
'APTSCLG304432787',
'APTSCLG305071995',
'APTSCLG306455540',
'APTSCLG307734535',
'APTSCLG308730630',
'APTSCLG309086123',
'APTSCLG310446958',
'APTSCLG311042705',
'APTSCLG312301669',
'APTSCLG313541290',
'APTSCLG314656681',
'APTSCLG315382456',
'APTSCLG316698812',
'APTSCLG317296824',
'APTSCLG318258461',
'APTSCLG319659187',
'APTSCLG320595713',
'APTSCLG321672830',
'APTSCLG322468098',
'APTSCLG323829928',
'APTSCLG324574730',
'APTSCLG325390715',
'APTSCLG326937478',
'APTSCLG327154466',
'APTSCLG328630544',
'APTSCLG329714999',
'APTSCLG330979716',
'APTSCLG331334747',
'APTSCLG332668368',
'APTSCLG333476750',
'APTSCLG334380571',
'APTSCLG335696855',
'APTSCLG336802417',
'APTSCLG337931184',
'APTSCLG338589669',
'APTSCLG339743703',
'APTSCLG340363412',
'APTSCLG341038063',
'APTSCLG342477392',
'APTSCLG343854560',
'APTSCLG344367177',
'APTSCLG345062282',
'APTSCLG346934232',
'APTSCLG347410442',
'APTSCLG348253031',
'APTSCLG349903840',
'APTSCLG350469443',
'APTSCLG351806127',
'APTSCLG352376938',
'APTSCLG353883327',
'APTSCLG354741214',
'APTSCLG355143099',
'APTSCLG356672764',
'APTSCLG357679811',
'APTSCLG358363506',
'APTSCLG359109122',
'APTSCLG360059458',
'APTSCLG361182764',
'APTSCLG362695952',
'APTSCLG363453468',
'APTSCLG364638240',
'APTSCLG365974880',
'APTSCLG366997006',
'APTSCLG367971252',
'APTSCLG368708459',
'APTSCLG369910992',
'APTSCLG370840367',
'APTSCLG371144110',
'APTSCLG372406659',
'APTSCLG373144412',
'APTSCLG374677705',
'APTSCLG375798732',
'APTSCLG376930682',
'APTSCLG377994416',
'APTSCLG378931660',
'APTSCLG379704469',
'APTSCLG380168288',
'APTSCLG381923015',
'APTSCLG382683225',
'APTSCLG383969931',
'APTSCLG384323809',
'APTSCLG385925685',
'APTSCLG386777553',
'APTSCLG387373560',
'APTSCLG388549820',
'APTSCLG389443717',
'APTSCLG390047754',
'APTSCLG391131702',
'APTSCLG392799332',
'APTSCLG393984616',
'APTSCLG394093903',
'APTSCLG395568504',
'APTSCLG396408451',
'APTSCLG397231155',
'APTSCLG398491162',
'APTSCLG399036727',
'APTSCLG400743641',
'APTSCLG401491612',
'APTSCLG402299737',
'APTSCLG403344053',
'APTSCLG404637240',
'APTSCLG405706437',
'APTSCLG406521984',
'APTSCLG407872892',
'APTSCLG408338403',
'APTSCLG409705394',
'APTSCLG410391630']


def create_faq_tile(cursor, college_id):
    """Create FAQ tile for a given college ID"""
    
    challenge_id = f"{college_id}FAQ"
    current_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Prepare the INSERT query (54 columns total, id is auto-increment)
    insert_query = """
    INSERT INTO challenges150 (
        challengeID, rideName, category, categorytype, activityCategory, sportType,
        tabsOrder, tileOrder, masterLeague, date, startedDate, endDate,
        assignChalleges, status, finished, fotolityONTimeline, videoFeedONTimeline,
        rideLogo, rideBanner, about, challengeInfo, inviteText, rewards,
        header, tabHeader, countdownTime, feedbackURL, eventType, eventTypes,
        event_category, totalAmount, amountRised, menuItems, challengeInfoButtons,
        challengeInfoButtonsTwo, leaderboard, promo, filter, popUp, amount,
        donationCard, milestoneCard, teamSize, city, webURL, mcardCreatives,
        dcardCreatives, subTile, leagueManagers, juryEnable, whichapp,
        searchable, enableExitLeague, privateMode, title
    ) VALUES (
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s
    )
    """
    
    # 54 values matching the 54 columns
    values = (
        challenge_id,                                           # 1. challengeID
        'FAQ',                                                 # 2. rideName
        'webview',                                              # 3. category
        'opentoall',                                            # 4. categorytype
        'multiple',                                             # 5. activityCategory
        '',                                                     # 6. sportType
        '',                                                     # 7. tabsOrder
        '0',                                                    # 8. tileOrder
        college_id,                                             # 9. masterLeague
        current_date,                                           # 10. date
        '2026-04-01',                                           # 11. startedDate
        '2028-12-31',                                           # 12. endDate
        '0',                                                    # 13. assignChalleges
        '1',                                                    # 14. status
        '0',                                                    # 15. finished
        '1',                                                    # 16. fotolityONTimeline
        '1',                                                    # 17. videoFeedONTimeline
        'https://cykul.in/dashboard/leagueAutomation/departments/FAQsv1.JPG',  # 18. rideLogo
        '',                                                     # 19. rideBanner
        '',                                                     # 20. about
        'http://13.126.20.47/app/lifeCykul/challengeInfo/challengeInfo.php',  # 21. challengeInfo
        '',                                                     # 22. inviteText
        'http://13.126.20.47/app/lifeCykul/rewards.php',       # 23. rewards
        'Name,Location,Dist(kms),Rank',                        # 24. header
        'Individual,Team',                                      # 25. tabHeader
        '0,0,0,0,0,0',                                          # 26. countdownTime
        '',                                                     # 27. feedbackURL
        'Private',                                              # 28. eventType
        'Private',                                              # 29. eventTypes
        None,                                                   # 30. event_category
        '0 K',                                                  # 31. totalAmount
        '0 K',                                                  # 32. amountRised
        'My Activities,Leader Board,Challenge Info,Invite',    # 33. menuItems
        'Record Activity,Leader Board,Challenge Info,Invite',  # 34. challengeInfoButtons
        'Challenge Info,Join,Leader Board,Invite',             # 35. challengeInfoButtonsTwo
        'Individual',                                           # 36. leaderboard
        'No',                                                   # 37. promo
        '1',                                                    # 38. filter
        'no',                                                   # 39. popUp
        '150',                                                  # 40. amount
        None,                                                   # 41. donationCard
        None,                                                   # 42. milestoneCard
        '5',                                                    # 43. teamSize
        None,                                                   # 44. city
        'https://vtuapts.zdotapps.in/api/student/faq/',              # 45. webURL
        None,                                                   # 46. mcardCreatives
        None,                                                   # 47. dcardCreatives
        '1',                                                    # 48. subTile
        None,                                                   # 49. leagueManagers
        '0',                                                    # 50. juryEnable
        'campuslife',                                           # 51. whichapp
        '1',                                                    # 52. searchable
        '1',                                                    # 53. enableExitLeague
        '1',                                                    # 54. privateMode
        '0'                                                     # 55. title
    )
    
    try:
        cursor.execute(insert_query, values)
        return True, challenge_id
    except mysql.connector.Error as err:
        return False, str(err)


def main():
    """Main function to add FAQ tiles for all colleges"""
    
    # Validate DB config
    if not all(DB_CONFIG.values()):
        print("ERROR: Please fill in all database credentials in DB_CONFIG")
        return
    
    if not COLLEGE_IDS:
        print("ERROR: Please add college IDs to COLLEGE_IDS list")
        return
    
    print("=" * 60)
    print("FAQ Tile Creation Script")
    print("=" * 60)
    print(f"Database: {DB_CONFIG['database']}")
    print(f"Colleges to process: {len(COLLEGE_IDS)}")
    print("=" * 60)
    
    try:
        # Connect to database
        print("\nConnecting to database...")
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("✓ Connected successfully")
        
        success_count = 0
        failed_count = 0
        
        # Process each college
        for college_id in COLLEGE_IDS:
            print(f"\nProcessing: {college_id}")
            success, result = create_faq_tile(cursor, college_id)
            
            if success:
                print(f"  ✓ Created FAQ tile: {result}")
                success_count += 1
            else:
                print(f"  ✗ Failed: {result}")
                failed_count += 1
        
        # Commit changes
        if success_count > 0:
            print("\nCommitting changes to database...")
            conn.commit()
            print("✓ Changes committed successfully")
        
        # Summary
        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        print(f"Total colleges: {len(COLLEGE_IDS)}")
        print(f"Successfully created: {success_count}")
        print(f"Failed: {failed_count}")
        print("=" * 60)
        
    except mysql.connector.Error as err:
        print(f"\n✗ Database error: {err}")
    
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()
        print("\nDatabase connection closed")


if __name__ == "__main__":
    main()
